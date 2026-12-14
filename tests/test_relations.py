import json
import unittest
from studio.desk import process


def growth(text,rows=None,**kw):
    return process(dict(source=dict(name='years.csv',columns=['年份','收入','单位'],
                       rows=rows if rows is not None else [['2024','100','万元'],['2025','120','万元']]),
                       rule=dict(keys=[0],value=1,unit=2),text=text,**kw))


class Relations(unittest.TestCase):
    def test_growth_original_20_and_30(self):
        for value,status,problems in [('20','MATCH',0),('30','RELATION_MISMATCH',1)]:
            text=f'2025年收入为120万元[R2]，同比增长{value}%。'
            r=growth(text)
            self.assertEqual([e['status'] for e in r['entries']],['MATCH',status],r)
            self.assertEqual(r['problem_count'],problems)
            self.assertEqual(r['entries'][1]['role'],'growth_rate')
            self.assertEqual(r['insights']['calculations'][0]['problem_id'],r['entries'][1]['problem_id'])
            self.assertNotIn('UNIT_MISMATCH',[e['status'] for e in r['entries']])
            for e in r['entries']:self.assertEqual(text[e['start']:e['stop']],e['original'])

    def test_accept_and_export_same_final_decision(self):
        text='2025年收入为120万元[R2]，同比增长30%。'
        r=growth(text)
        fixed=growth(text,edits={'1':dict(original=r['entries'][1]['original'],accept=True)})
        self.assertTrue(fixed['complete'],fixed)
        self.assertIn('20%',fixed['revised'])
        exported=growth(text,edits={'1':dict(original=r['entries'][1]['original'],accept=True)},action='bundle',format='json')
        self.assertEqual(json.loads(exported)['metadata']['problem_count'],0)

    def test_missing_zero_unit_negation_and_reference(self):
        text='2025年收入为120万元[R2]，同比增长20%。'
        for rows in [[['2025','120','万元']],[['2024','0','万元'],['2025','120','万元']],
                     [['2024','100','元'],['2025','120','万元']]]:
            self.assertFalse(growth(text,rows)['complete'])
            self.assertEqual(growth(text,rows)['entries'][-1]['status'],'RELATION_REVIEW')
        for fragment in ['同比不增长20%','同比增长20万元','同比增长20% [R9]']:
            r=growth('2025年收入为120万元[R2]，'+fragment+'。')
            self.assertFalse(r['complete'])
            self.assertEqual(r['entries'][-1]['status'],'RELATION_REVIEW')

    def test_mixed_currency_scales_explain_only_the_cross_period_problem(self):
        text='2025年收入为120万元[R2]，同比增长20%。'
        rows=[['2024','100','元'],['2025','120','万元']]
        r=growth(text,rows)
        self.assertEqual([e['status'] for e in r['entries']],['MATCH','RELATION_REVIEW'])
        self.assertEqual(r['problem_count'],1)
        self.assertIn('基期',r['entries'][1]['reason'])
        self.assertFalse(r['complete'])
        for unit in ['元','亿元','万元和元']:
            with self.subTest(unit=unit):
                self.assertNotEqual(growth(text.replace('万元',unit),rows)['entries'][0]['status'],'MATCH')

    def test_direction_and_fix(self):
        src=dict(name='sales.csv',columns=['地区','季度','销售额','单位'],rows=[['华东','一季度','120','万元'],['华南','一季度','80','万元']])
        data=dict(source=src,rule=dict(keys=[0,1],value=2,unit=3),text='华南一季度销售额为80万元[R2]，超过了华东一季度的120万元[R1]。')
        r=process(data)
        self.assertEqual(r['problem_count'],1,r)
        self.assertEqual(r['entries'][-1]['status'],'RELATION_MISMATCH')
        fixed=process(dict(data,edits={'1':dict(original=r['entries'][1]['original'],accept=True)}))
        self.assertTrue(fixed['complete'],fixed)
        bad=process(dict(data,text=data['text'].replace('[R1]','[R9]')))
        self.assertEqual(bad['entries'][-1]['status'],'RELATION_REVIEW')

    def test_difference_ratio_points_and_ambiguity(self):
        src=dict(name='s.csv',columns=['地区','销售额','单位'],rows=[['华东','120','万元'],['华南','80','万元']])
        for text in ['华东销售额比华南高40万元。','华东销售额占比为60%。']:
            r=process(dict(source=src,rule=dict(keys=[0],value=1,unit=2),text=text))
            self.assertEqual(r['entries'][0]['status'],'MATCH',r)
        r=growth('2025年收入同比提升3个百分点。')
        self.assertEqual(r['entries'][0]['status'],'RELATION_REVIEW')

    def test_assumption_scope_also_blocks_calculation(self):
        r=growth('# 假设场景\n2025年收入为120万元[R2]，同比增长20%。')
        self.assertEqual(r['entries'][-1]['status'],'RELATION_REVIEW')
        self.assertFalse(r['complete'])

    def test_temporal_roles_and_document_issue_count(self):
        r=growth('2025年收入为120万元[R2]，同比增长20%。')
        self.assertEqual(r['entries'][0]['role'],'current_value')
        self.assertEqual([e['role'] for e in r['entries'][1]['relation']['evidence']],['base_value','current_value'])
        r=growth('2025年收入同比提升3个百分点。',rows=[['2024','90','%'],['2025','93','%']])
        self.assertEqual(r['entries'][0]['status'],'MATCH')
        src=dict(name='s.csv',columns=['地区','销售额','单位'],rows=[['华东','120','万元'],['华南','80','万元'],['华南','80','万元']])
        r=process(dict(source=src,rule=dict(keys=[0],value=1,unit=2),text='华东销售额比华南高40万元。'))
        self.assertEqual(r['entries'][0]['status'],'RELATION_REVIEW')
