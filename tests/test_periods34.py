import unittest
from studio.desk import process


def data(text,rows=None,monthly=False):
    return dict(source=dict(name='period.csv',columns=['年份','月份' if monthly else '季度','地区','订单量','单位'],
                 rows=rows or ([['2024','1','华东','80','件'],['2024','12','华东','100','件'],['2025','1','华东','120','件']] if monthly else
                               [['2024','一季度','华东','80','件'],['2024','四季度','华东','100','件'],['2025','一季度','华东','120','件']])),
                rule=dict(keys=[0,1,2],value=3,unit=4),text=text)


class Periods34(unittest.TestCase):
    def test_quarter_and_month_yoy_mom(self):
        for monthly,period in [(False,'一季度'),(True,'1月')]:
            for op,value in [('环比','20'),('同比','50')]:
                r=process(data(f'2025年{period}华东订单量为120件[R3]，{op}增长{value}%。',monthly=monthly))
                self.assertTrue(r['complete'],r)
                e=r['entries'][-1]['relation']['evidence']
                self.assertEqual([x['ref'] for x in e],['R2','R3'] if op=='环比' else ['R1','R3'])

    def test_wrong_flat_repair_and_correct_flat(self):
        t='2025年一季度华东订单量为120件[R3]，环比持平。'
        r=process(data(t));self.assertEqual(r['entries'][-1]['status'],'RELATION_MISMATCH')
        e=r['entries'][-1];self.assertTrue(e['suggestion'])
        fixed=process(dict(data(t),edits={'1':dict(original=e['original'],accept=True)}))
        self.assertTrue(fixed['complete'],fixed)
        rows=[['2024','四季度','华东','120','件'],['2025','一季度','华东','120','件']]
        self.assertTrue(process(data('2025年一季度华东订单量为120件[R2]，环比持平。',rows))['complete'])

    def test_reject_missing_subject_period_conflict_and_qualifiers(self):
        text='2025年一季度华东订单量为120件[R3]，环比增长20%。'
        base=data(text)
        variants=[data(text.replace('华东','华北')),data(text.replace('一季度','')),
                  data(text.replace('环比增长','环比未增长')),data(text.replace('环比增长','环比预计增长')),
                  data(text.replace('20%','20%且同比增长50%')),data(text.replace('20%','20%[R9]'))]
        for mutate in ('unit','duplicate','zero','missing'):
            rows=[r[:] for r in base['source']['rows']]
            if mutate=='unit':rows[1][-1]='箱'
            if mutate=='duplicate':rows.append(rows[1][:])
            if mutate=='zero':rows[1][3]='0'
            if mutate=='missing':rows.pop(1)
            variants.append(data(text,rows))
        for d in variants:self.assertFalse(process(d)['complete'],d)

    def test_same_subject_multiple_metrics(self):
        d=dict(source=dict(name='m.csv',columns=['年份','季度','地区','订单量','收入','单位'],
               rows=[['2024','四季度','华东','100','200','件'],['2025','一季度','华东','120','240','件']]),
               rule=dict(keys=[0,1,2],value=3,values=[3,4],unit=5),
               text='2025年一季度华东订单量为120件[R2]，环比增长20%，收入为240件[R2]，环比增长20%。')
        r=process(d);self.assertTrue(r['complete'],r)
        self.assertEqual([e['relation']['metric'] for e in r['entries'] if e.get('relation')],['订单量','收入'])

    def test_numeric_quarter_and_two_separate_relations(self):
        rows=[['2024','1','华东','80','件'],['2024','4','华东','100','件'],['2025','1','华东','120','件']]
        r=process(data('2025年第一季度华东订单量为120件[R3]，环比增长20%，同比增长50%。',rows))
        self.assertTrue(r['complete'],r)
        self.assertEqual([e['relation']['refs'] for e in r['entries'] if e.get('relation')],[['R2','R3'],['R1','R3']])

    def test_annual_previous_year_and_no_rounding(self):
        d=dict(source=dict(name='a.csv',columns=['年份','地区','订单量','单位'],rows=[['2024','华东','100','件'],['2025','华东','120','件']]),
               rule=dict(keys=[0,1],value=2,unit=3),text='2025年华东订单量为120件[R2]，环比增长20%。')
        self.assertTrue(process(d)['complete'])
        d['source']['rows']=[['2024','华东','3','件'],['2025','华东','4','件']]
        d['text']='2025年华东订单量为4件[R2]，环比增长33.33%。'
        r=process(d)
        self.assertFalse(r['complete']);self.assertIsNone(r['entries'][-1]['suggestion'])
