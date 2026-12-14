import copy
import unittest
from unittest.mock import patch
from studio.desk import check


def source():
    return dict(name='sales.csv',sheet='',sha='fixture',columns=['地区','季度','销售额','利润','单位'],
                rows=[['华东','一季度','120','25','万元'],['华南','一季度','80','12','万元'],
                      ['华南','二季度','120','20','万元']],lines=[2,3,4])


RULE=dict(keys=[0,1],value=2,values=[2,3],unit=4)


class ContextTests(unittest.TestCase):
    def run_report(self, text, **kw):
        return check(dict(source=source(),rule=RULE,text=text,**kw))

    def test_nested_heading_cannot_cancel_parent_assumption(self):
        text=('# 假设场景\n## 一季度\n华东销售额为120万元 [R1]。\n'
              '### 分区\n华南一季度销售额为80万元 [R2]。\n'
              '## 另一小节\n华东一季度销售额为120万元 [R1]。\n'
              '# 实际结果\n华东一季度销售额为120万元 [R1]。')
        r=self.run_report(text)
        self.assertEqual([e['status'] for e in r['entries']], ['SEMANTIC_REVIEW']*3+['MATCH'])
        self.assertEqual(r['verified'],1)
        for e in r['entries']:
            self.assertEqual(text[e['start']:e['stop']],e['original'])

    def test_inner_assumption_ends_at_sibling_or_parent(self):
        for title in ('## 核实结果','# 核实结果'):
            text=('# 报告\n## 假设\n#### 数据\n华东一季度销售额为120万元 [R1]。\n'
                  +title+'\n华东一季度销售额为120万元 [R1]。')
            for mode in ('auto','off'):
                r=self.run_report(text,contextMode=mode,numbersOnly=True)
                self.assertEqual([e['status'] for e in r['entries']],['SEMANTIC_REVIEW','MATCH'])

    def test_original_natural_expression(self):
        text='一季度，华东销售额达到120万元，华南为90万元。整体表现良好。'
        r=self.run_report(text)
        self.assertEqual([e['status'] for e in r['entries']],['SUPPORTED','VALUE_MISMATCH'])
        self.assertEqual(len(r['unparsed']),1)
        self.assertTrue(all(e['inherited'] for e in r['entries']))
        for e in r['entries']:self.assertEqual(text[e['start']:e['stop']],e['original'])

    def test_original_multi_metric(self):
        r=self.run_report('华东一季度销售额为120万元。华东一季度利润为26万元。')
        self.assertEqual([(e['metric'],e['value_col'],e['status']) for e in r['entries']],
                         [('销售额',2,'SUPPORTED'),('利润',3,'VALUE_MISMATCH')])

    def test_subject_ellipsis_and_title_units(self):
        r=self.run_report('# 第一季度\n以下金额均以万元计\n华东销售额为120，利润为25。')
        self.assertEqual([e['status'] for e in r['entries']],['SUPPORTED','SUPPORTED'])
        self.assertTrue(any('主语' in s for s in r['entries'][1]['inherited']))
        self.assertTrue(any('单位' in s for s in r['entries'][1]['inherited']))

    def test_respectively_and_edits_preserve_original(self):
        text='一季度，华东、华南销售额分别为120万元和90万元。'
        r=self.run_report(text)
        self.assertEqual([e['status'] for e in r['entries']],['SUPPORTED','VALUE_MISMATCH'])
        self.assertEqual(r['entries'][1]['expected'],'80')
        edit={'1':dict(original=r['entries'][1]['original'],accept=True)}
        fixed=self.run_report(text,edits=edit)
        self.assertIn('80万元',fixed['revised'])
        self.assertEqual(fixed['entries'][1]['recheck'],'MATCH')

    def test_singular_pronoun_two_metrics(self):
        s=dict(name='models.csv',columns=['模型','准确率','召回率','单位'],
               rows=[['Model A','91','88','%'],['Model B','90','85','%']])
        r=check(dict(source=s,rule=dict(keys=[0],value=1,values=[1,2],unit=3),
                     text='Model A 准确率为91%。该模型召回率为88%。'))
        self.assertEqual([e['status'] for e in r['entries']],['SUPPORTED','SUPPORTED'])
        self.assertTrue(r['entries'][1]['inherited'])

    def test_year_and_quarter_heading(self):
        s=source();s['columns'].insert(1,'年份')
        for row in s['rows']:row.insert(1,'2025')
        r=check(dict(source=s,rule=dict(keys=[0,1,2],value=3,values=[3,4],unit=5),
                     text='# 2025年第一季度\n华东销售额为120万元。'))
        self.assertEqual(r['entries'][0]['status'],'SUPPORTED')
        self.assertEqual(len(r['entries'][0]['inherited']),2)

    def test_off_and_individual_exclusion(self):
        text='一季度，华东销售额为120万元，华南为80万元。'
        off=self.run_report(text,contextMode='off')
        self.assertTrue(all(e['status']!='MATCH' and e['status']!='SUPPORTED' for e in off['entries']))
        r=self.run_report(text,excludeContext=[1])
        self.assertEqual(r['entries'][0]['status'],'SUPPORTED')
        self.assertNotEqual(r['entries'][1]['status'],'SUPPORTED')
        self.assertEqual(r['entries'][1]['inherited'],[])

    def test_numeric_scope_still_rejects_wrong_ref_and_qualifiers(self):
        r=self.run_report('一季度，华东销售额为120万元。',numbersOnly=True)
        self.assertEqual(r['entries'][0]['status'],'MATCH')
        self.assertFalse(r['entries'][0]['reference_checked'])
        for text in ['一季度，华东销售额不为120万元。','一季度，华东销售额约120万元。']:
            self.assertEqual(self.run_report(text,numbersOnly=True)['entries'][0]['status'],'SEMANTIC_REVIEW')
        r=self.run_report('一季度，华东销售额为120万元 [R3]。',numbersOnly=True)
        self.assertEqual(r['entries'][0]['status'],'CITATION_KEY_MISMATCH')

    def test_ambiguity_and_no_quarter_guess(self):
        for text in ['华东销售额为120万元。', '一季度与二季度，华东销售额为120万元。',
                     '一季度，华东和华南销售额为120万元。']:
            r=self.run_report(text)
            self.assertFalse(any(e['status'] in ('MATCH','SUPPORTED') for e in r['entries']),r)
        r=self.run_report('一季度，华东、华南销售额分别为120万元。')
        self.assertEqual(r['entries'],[])

    def test_conflicts_multi_metric_unit_and_unknown_content(self):
        s=source();s['rows'].append(['华东','一季度','120','99','万元'])
        s['lines'].append(5)
        r=check(dict(source=s,rule=RULE,text='华东一季度利润为25万元 [R1]。'))
        self.assertEqual(r['entries'][0]['status'],'GROUP_CONFLICT')
        alt=source();alt['name']='other.csv';alt['rows'][0][3]='99'
        r=self.run_report('华东一季度利润为25万元 [R1]。',others=[alt])
        self.assertEqual(r['entries'][0]['status'],'SOURCE_CONFLICT')
        r=self.run_report('一季度，华东销售额可持续达到120万元。')
        self.assertEqual(r['entries'][0]['status'],'SEMANTIC_REVIEW')

    def test_no_unit_source_is_not_unit_evidence(self):
        s=source();s['columns'].pop()
        for row in s['rows']:row.pop()
        r=check(dict(source=s,rule=dict(keys=[0,1],value=2,values=[2,3],unit=None),
                     text='一季度，华东销售额为120万元 [R1]。'))
        self.assertEqual(r['entries'][0]['status'],'SEMANTIC_REVIEW')

    def test_plural_pronoun_and_new_heading_do_not_reuse_old_subject(self):
        r=self.run_report('一季度，华东、华南销售额分别为120万元和80万元。该地区利润为12万元。')
        self.assertNotIn(r['entries'][-1]['status'],('MATCH','SUPPORTED'))
        r=self.run_report('# 第一季度\n\n华东销售额为120万元。\n# 新的部分\n华南销售额为80万元。')
        self.assertEqual(r['entries'][0]['status'],'SUPPORTED')
        self.assertNotIn(r['entries'][-1]['status'],('MATCH','SUPPORTED'))

    def test_missing_multi_metric_unit_never_passes(self):
        s=source();s['rows'].append(['华东','一季度','120','25','']);s['lines'].append(5)
        r=check(dict(source=s,rule=RULE,text='一季度，华东利润为25万元 [R1]。'))
        self.assertNotIn(r['entries'][0]['status'],('MATCH','SUPPORTED'))

    def test_physical_metric_cell_and_registered_formula(self):
        s=source();s['lines']=[4,8,9];s['formulas']={'D4':'=C4*0.2'}
        alt=dict(name='other.xlsx',columns=['利润','单位','季度','地区','销售额'],
                 rows=[['25','万元','一季度','华东','120']],lines=[17],formulas={'A17':'=E17*0.2'})
        r=check(dict(source=s,rule=RULE,text='华东一季度利润为25万元 [R1]。',others=[alt]))
        dependencies=r['entries'][0]['dependencies']
        self.assertEqual([(d['cell'],d['formula']) for d in dependencies],
                         [('D4','=C4*0.2'),('A17','=E17*0.2')])

    def test_process_insights_scope_and_export_format(self):
        from studio.desk import process
        data=dict(source=source(),rule=RULE,text='华东一季度销售额为120万元 [R1]。')
        with patch('studio.insights.analyze',return_value=dict(conflicts=[],calculations=[])) as analyze:
            r=process(data)
            self.assertTrue(r['complete'])
            self.assertEqual(analyze.call_args.args[0]['text'],r['revised'])
        with patch('studio.insights.analyze',return_value=dict(conflicts=[{'type':'test'}],calculations=[])):
            self.assertFalse(process(data)['complete'])
        with patch('studio.insights.analyze',return_value=dict(conflicts=[],calculations=[{'status':'REVIEW'}])):
            with patch('studio.revision.bundle',return_value={'ok':True}) as bundle:
                process(dict(data,action='bundle',format='docx'))
                self.assertEqual(bundle.call_args.kwargs['format'],'docx')
                self.assertFalse(bundle.call_args.kwargs['metadata']['complete'])
                self.assertIn('insights',bundle.call_args.kwargs['metadata'])

    def test_b1_inline_unit_declaration_never_consumes_claims(self):
        for prefix in ('以下金额均以万元计，','单位：万元，'):
            r=self.run_report(prefix+'华东一季度销售额为999万元 [R1]。\n华南一季度销售额为80万元 [R2]。')
            self.assertFalse(r['complete'])
            self.assertEqual([e['status'] for e in r['entries']],['VALUE_MISMATCH','MATCH'])
            r=self.run_report(prefix+'华东一季度神秘值为999万元 [R1]。')
            self.assertFalse(r['complete'])
            self.assertTrue(r['unparsed'] or r['pending'])

    def test_b1_unknown_declaration_invalidates_previous_unit(self):
        r=self.run_report('单位：万元\n单位：火星币，华东一季度销售额为120 [R1]。')
        self.assertFalse(r['complete'])
        self.assertNotIn(r['entries'][0]['status'],('MATCH','SUPPORTED'))
        self.assertFalse(any('单位声明' in x for x in r['entries'][0]['inherited']))
        for text in ['单位：万元\n单位：，华东一季度销售额为120 [R1]。',
                     '单位：万元，华东一季度销售额为120亿元 [R1]。']:
            r=self.run_report(text)
            self.assertFalse(r['complete'])
            self.assertNotIn(r['entries'][0]['status'],('MATCH','SUPPORTED'))

    def test_b2_semantic_prefix_survives_comma_but_not_sentence(self):
        for prefix in ('并非真实结果','假设','预计','如果','不是实际数据'):
            for context_mode in ('auto','off'):
                r=self.run_report(prefix+'，华东一季度销售额为120万元 [R1]。',contextMode=context_mode)
                self.assertEqual(r['verified'],0)
                self.assertEqual(r['entries'][0]['status'],'SEMANTIC_REVIEW')
            positive=self.run_report(prefix+'。华东一季度销售额为120万元 [R1]。')
            self.assertEqual(positive['entries'][0]['status'],'MATCH')

    def test_b3_metric_inheritance_is_disclosed_and_retractable(self):
        text='华东一季度销售额为120万元，华南一季度为80万元，华东一季度利润为25万元。'
        r=self.run_report(text,numbersOnly=True)
        self.assertTrue(any('指标' in s for s in r['entries'][1]['inherited']))
        revoked=self.run_report(text,numbersOnly=True,excludeContext=[1])
        self.assertFalse(revoked['complete'])
        self.assertEqual(len(revoked['entries']),3)
        self.assertNotEqual(revoked['entries'][1]['status'],'MATCH')
        self.assertEqual(revoked['entries'][2]['status'],'MATCH')
        self.assertEqual(revoked['revised'],text)

    def test_unreferenced_wrong_value_suggestion_can_complete(self):
        text='一季度，华东销售额为120万元，华南为90万元。'
        r=self.run_report(text)
        self.assertIn('[R2]',r['entries'][1]['suggestion'])
        edits={str(i):dict(original=e['original'],accept=True) for i,e in enumerate(r['entries'])}
        fixed=self.run_report(text,edits=edits)
        self.assertTrue(fixed['complete'],fixed)
        self.assertIn('80万元 [R2]',fixed['revised'])

    def test_b1_all_export_formats_receive_blocked_metadata(self):
        from studio.desk import process
        from studio.revision import bundle
        from io import BytesIO
        from zipfile import ZipFile
        import json
        data=dict(source=source(),rule=RULE,text='以下金额均以万元计，华东一季度销售额为999万元 [R1]。\n华南一季度销售额为80万元 [R2]。')
        for fmt in ('zip','docx','tracked','xlsx','pdf','json'):
            with self.subTest(format=fmt),patch('studio.revision.bundle',wraps=bundle) as wrapped:
                raw=process(dict(data,action='bundle',format=fmt))
                self.assertFalse(wrapped.call_args.kwargs['metadata']['complete'])
                self.assertEqual(wrapped.call_args.kwargs['entries'][0]['status'] if 'entries' in wrapped.call_args.kwargs else wrapped.call_args.args[2][0]['status'],'VALUE_MISMATCH')
                self.assertTrue(raw)
                if fmt=='json':self.assertFalse(json.loads(raw)['metadata']['complete'])
                if fmt=='zip':
                    with ZipFile(BytesIO(raw)) as archive:
                        self.assertFalse(json.loads(archive.read('核验结果.json'))['metadata']['complete'])
                if fmt in ('docx','tracked'):
                    with ZipFile(BytesIO(raw)) as archive:
                        xml=''.join(archive.read(n).decode('utf-8') for n in archive.namelist() if n.startswith('word/footer') and n.endswith('.xml'))
                        self.assertIn('需复核',xml)
                        self.assertNotIn('所选项目匹配',xml)

    def test_b2_suffix_open_newline_and_assumption_heading(self):
        cases=[
            '华东一季度销售额为120万元 [R1]，但上述并非实际数据。',
            '假设，\n华东一季度销售额为120万元 [R1]。',
            '# 假设场景\n华东一季度销售额为120万元 [R1]。',
            '假设：\n华东一季度销售额为120万元 [R1]。',
        ]
        for text in cases:
            for mode in ('auto','off'):
                r=self.run_report(text,contextMode=mode)
                self.assertEqual(r['entries'][0]['status'],'SEMANTIC_REVIEW',text)
                self.assertEqual(r['verified'],0)
                e=r['entries'][0]
                self.assertEqual(text[e['start']:e['stop']],e['original'])

    def test_b2_sentence_newline_and_next_heading_scope_controls(self):
        cases=[
            '假设。华东一季度销售额为120万元 [R1]。',
            '假设\n华东一季度销售额为120万元 [R1]。',
            '华东一季度销售额为120万元 [R1]。整体表现良好。',
            '华东一季度销售额为120万元 [R1]，整体表现良好。',
            '华东一季度销售额为120万元 [R1]，但整体表现不佳。',
            '华东一季度销售额为120万元 [R1]，不过整体表现良好。',
            '# 假设场景\n# 实际结果\n华东一季度销售额为120万元 [R1]。',
        ]
        for text in cases:
            r=self.run_report(text)
            self.assertEqual(r['entries'][0]['status'],'MATCH',text)
        text='# 假设场景\n华东一季度销售额为120万元 [R1]。\n\n华南一季度销售额为80万元 [R2]。\n# 实际结果\n华东一季度销售额为120万元 [R1]。'
        r=self.run_report(text)
        self.assertEqual([e['status'] for e in r['entries']],['SEMANTIC_REVIEW','SEMANTIC_REVIEW','MATCH'])


if __name__=='__main__':unittest.main()
