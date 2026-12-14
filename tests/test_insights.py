import unittest

from studio.insights import analyze


def run(text, columns, rows, **rule):
    data = dict(text=text,source=dict(columns=columns, rows=rows, name='data.csv'))
    if rule:
        data['rule'] = rule
    return analyze(data)['calculations'][0]


class Insights(unittest.TestCase):
    def test_original_growth(self):
        q = '2025年收入达到120万元，同比增长30%。'
        for labels, rows in [
            (['年份','收入'],[['2024','100 万元'],['2025','120 万元']]),
            (['年份','收入（万元）'],[['2025年','120'],['2024年','100']]),
            (['年份','收入','单位'],[['2024','100','万元'],['2025','120','万元']]),
        ]:
            hit = run(q,labels,rows)
            self.assertEqual((hit['status'],hit['result']),('MISMATCH','20'))
            self.assertIn('120',hit['formula'])
            self.assertEqual(set(hit['refs']),{'R1','R2'})
            self.assertEqual(hit['point']['status'],'MATCH')
        self.assertEqual(run(q,['年份','收入'],[['2024','100'],['2025','120']])['status'],'REVIEW')

    def test_periods(self):
        columns=['年份','季度','地区','销售额','单位']
        rows=[['2024','第一季度','华东','40','万元'],['2024','Q4','华东','80','万元'],
              ['2025','一季度','华东','120','万元'],['2025','一季度','华南','40','万元']]
        for name,answer in [('同比','200'),('环比','50')]:
            hit=run('2025年第一季度华东销售额'+name+'增长'+answer+'%。',columns,rows)
            self.assertEqual((hit['status'],hit['result']),('MATCH',answer))
        self.assertEqual(run('2025年第一季度销售额环比增长50%。',columns,rows)['status'],'REVIEW')
        self.assertEqual(run('2025年销售额环比增长50%。',columns,rows)['status'],'REVIEW')
        self.assertEqual(run('2025年第一季度华东销售额环比增长50%。',columns,rows[2:])['status'],'REVIEW')

    def test_comparison(self):
        cols=['地区','季度','销售额','单位']
        rows=[['华东','一季度','120','万元'],['华南','一季度','80','万元']]
        for s in ['华东比华南高出40万元','一季度，华东销售额比华南高40万元','华南比华东少40万元',
                  '华东销售额占比为60%','华东销售额排名第一','华东比华南高出50%']:
            self.assertEqual(run(s,cols,rows)['status'],'MATCH',s)
        for s in ['华东比华南高出80万元','华南比华东高40万元','华南销售额排名第一']:
            self.assertEqual(run(s,cols,rows)['status'],'MISMATCH',s)
        self.assertEqual(run('华东比华南高出40万元',cols,rows+[rows[1]])['status'],'REVIEW')
        self.assertEqual(run('华东比华南高出40万元',cols,rows+[['华南','二季度','80','万元']])['status'],'REVIEW')

    def test_aggregates(self):
        cols=['地区','销售额','单位','权重']
        rows=[['华东','120','万元','3'],['华南','80','万元','1']]
        for s,val in [('合计','200'),('平均值','100'),('最大值','120'),('最小值','80'),
                      ('加权平均值','110'),('差值','40')]:
            hit = run('销售额'+s+'为'+val+'万元。',cols,rows)
            self.assertEqual((hit['status'],hit['result']),('MATCH',val),s)
        self.assertEqual(run('销售额加权平均为110万元',cols,rows,keys=[0],values=[1],unit=2,weight=3)['status'],'MATCH')

    def test_percentage_points(self):
        cols=['年份','准确率']
        rows=[['2024','90%'],['2025','93%']]
        a=run('2025年准确率同比提升5个百分点。',cols,rows)
        self.assertEqual((a['status'],a['result'],a['unit']),('MISMATCH','3','个百分点'))
        self.assertEqual(run('2025年准确率同比提升5个百分点。',cols,[['2024','90'],['2025','93']])['status'],'REVIEW')

    def test_multiple_metrics_and_uncertainty(self):
        cols=['地区','销售额','利润','单位']
        rows=[['华东','120','30','万元'],['华南','80','10','万元']]
        for text in ['华东比华南高40万元','销售额和利润合计200万元','利润合计约40万元','预计利润合计40万元','利润合计40万元或50万元']:
            self.assertEqual(run(text,cols,rows,keys=[0],values=[1,2],unit=3)['status'],'REVIEW',text)
        self.assertEqual(run('利润合计40万元',cols,rows,keys=[0],values=[1,2],unit=3)['status'],'MATCH')
        self.assertEqual(run('销售额合计200万元',cols,rows,keys=[0],values=[1,2],unit=3)['status'],'MATCH')

    def test_no_valid_baseline(self):
        for rows in [[['2024','0'],['2025','20']],[['2024','1元'],['2025','20万元']],
                     [['2024','-10'],['2025','20']],[['2025','120']]]:
            self.assertEqual(run('2025年收入同比增长20%。',['年份','收入'],rows)['status'],'REVIEW')

    def test_document_only(self):
        s='摘要写准确率为92.3%；\n正文写准确率为93.2%；\n表格写准确率为92.3%；\n结论写提升了5个百分点，实际只提升了3个百分点。'
        out=analyze({'text':s})
        self.assertEqual(out['calculations'],[])
        self.assertEqual(len(out['conflicts']),2,out)
        self.assertEqual([i['line'] for i in out['conflicts'][0]['items']],[1,2,3])
        self.assertEqual(analyze(dict(source=None,text='模型A准确率91%。模型B准确率92%。'))['conflicts'],[])
        self.assertEqual(analyze(dict(text='2024年收入100万元，2025年收入120万元。'))['conflicts'],[])
        self.assertEqual(analyze(dict(text='一季度收入100万元。二季度收入120万元。'))['conflicts'],[])

    def test_internal_table(self):
        text='摘要：准确率达到92%。\n| 指标 | 结果 |\n|---|---|\n|准确率|95%|'
        self.assertEqual(len(analyze(dict(text=text))['conflicts']),1)
        self.assertEqual(analyze(dict(text='准确率为92.30%，准确率92.3%。'))['conflicts'],[])

    def test_internal_point_change(self):
        text='准确率从90%提高至93%，提升了5个百分点。'
        hit=analyze({'text':text})['conflicts'][0]
        self.assertEqual(hit['metric'],'准确率')
        self.assertIn('3个百分点',hit['reason'])
        self.assertFalse(analyze({'text':text.replace('5个','3个')})['conflicts'])

    def test_scope_and_inconsistent_current_value(self):
        cols=['地区','销售额','单位']
        rows=[['华东','120','万元'],['华南','80','万元']]
        for text in ['华北销售额合计200万元','华东比华北高出40万元','华东比华南高出40万元？']:
            self.assertEqual(run(text,cols,rows)['status'],'REVIEW')
        hit=run('2025年收入达到150万元，同比增长20%。',['年份','收入'],[['2024','100万元'],['2025','120万元']])
        self.assertEqual(hit['point']['status'],'MISMATCH')
        self.assertNotEqual(hit['status'],'MATCH')
