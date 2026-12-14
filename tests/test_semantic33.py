import ast
import json
from hashlib import sha256
from pathlib import Path
import unittest
from studio.desk import process


def check(tail,value='120',**extra):
    return process(dict(source=dict(name='years.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025',value,'万元']]),
                        rule=dict(keys=[0],value=1,unit=2),text=f'2025年收入为{value}万元[R2]，'+tail+'。',**extra))


def feedback_cases():
    path=Path(__file__).resolve().parents[3]/'review/OmniAgent-0.10.0-retest/replay_claims.py'
    nodes=[n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='cases']
    scope=dict(sha256=sha256,json=json)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'provided-feedback-cases','exec'),scope)
    return list(scope['cases']())


class Semantic33(unittest.TestCase):
    def test_feedback20(self):
        for key,source,text,goal,_ in feedback_cases():
            with self.subTest(case=key):
                r=process(dict(source=source,rule=dict(keys=[0],value=1,unit=2),text=text))
                self.assertEqual(r['complete'],goal)
                self.assertEqual(r['entries'][0]['status'],'MATCH')

    def test_internal_negations_and_independent_contrast(self):
        for word in ('未','并未','没有','并非','未曾','不是'):
            r=check('同比'+word+'增长20%')
            self.assertFalse(r['complete']);self.assertEqual(r['entries'][0]['status'],'MATCH')
            self.assertIsNone(r['entries'][-1]['suggestion'])
        r=check('未达目标，但同比增长20%')
        self.assertEqual(r['entries'][-1]['status'],'MATCH')
        self.assertTrue(r['unparsed'])

    def test_aliases_and_semantic_trace(self):
        for tail in ('较上年增长20%','比去年同期提高20%','与去年相比增加20%','相较上一年度提升20%'):
            r=check(tail);self.assertTrue(r['complete'],tail)
            s=r['entries'][-1]['semantic']
            self.assertEqual((s['current_period'],s['base_period']),(2025,2024))
            self.assertEqual(s['polarity'],'affirmative')

    def test_signed_direction_repair_and_flat(self):
        for value,tail,expected in [('120','同比下降30%','增长20%'),('120','同比下降20%','增长20%'),
                                    ('80','同比下降30%','下降20%'),('80','同比增长20%','下降20%'),
                                    ('100','同比增长30%','持平')]:
            r=check(tail,value);e=r['entries'][-1]
            self.assertIn(expected,e['suggestion']);self.assertTrue(e['suggestion_validated'])
            fixed=check(tail,value,edits={'1':dict(original=e['original'],accept=True)})
            self.assertTrue(fixed['complete'],fixed)
            self.assertEqual(fixed['entries'][0]['status'],'MATCH')

    def test_multiplier_is_not_percent(self):
        r=process(dict(source=dict(name='y.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025','120','万元']]),
                       rule=dict(keys=[0],value=1,unit=2),text='2025年收入是2024年的1.2倍。'))
        e=r['entries'][0]
        self.assertEqual(e['status'],'MATCH',r)
        self.assertEqual(e['relation']['unit'],'倍')
        self.assertEqual(e['semantic']['operation'],'ratio_multiple')

    def test_batch_repair_and_negation_cannot_borrow_accept(self):
        text='2025年收入为120万元[R2]，同比下降30%。2025年收入为120万元[R2]，同比增长30%。'
        data=dict(source=dict(name='y.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025','120','万元']]),rule=dict(keys=[0],value=1,unit=2),text=text)
        r=process(data)
        edits={str(i):dict(original=e['original'],accept=True) for i,e in enumerate(r['entries']) if e.get('suggestion')}
        self.assertTrue(process(dict(data,edits=edits))['complete'])
        denied=check('同比没有增长20%')
        fixed=check('同比没有增长20%',edits={'1':dict(original=denied['entries'][1]['original'],accept=True)})
        self.assertFalse(fixed['complete']);self.assertEqual(fixed['revised'],denied['revised'])

    def test_heading_scope_not_cancelled_by_contrast(self):
        r=process(dict(source=dict(name='y.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025','120','万元']]),rule=dict(keys=[0],value=1,unit=2),text='# 假设场景\n2025年收入为120万元[R2]，未达目标，但同比增长20%。'))
        self.assertEqual(r['entries'][-1]['status'],'RELATION_REVIEW')

    def test_additional_semantics_are_not_erased(self):
        for tail in ('同比持平且增长20%','同比增长-20%','同比下降-20%','同比降至20%','同比降幅20%',
                     '同比否认增长20%','同比尚未增长20%','同比并不增长20%','同比从未增长20%',
                     '同比估计增长20%','同比将增长20%','同比力争增长20%','同比增长至少20%',
                     '同比增长20%至30%','同比增长20%[R1][R2]'):
            r=check(tail)
            self.assertFalse(r['complete'],tail)
            self.assertEqual(r['entries'][0]['status'],'MATCH')
            self.assertIsNone(r['entries'][-1]['suggestion'])

    def test_reverse_multiplier_and_missing_metric_refuse(self):
        source=dict(name='y.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025','120','万元']])
        for text in ('2024年收入是2025年的1.2倍。','2025年收入是2024年的1.2倍[R1][R2]。','2025年同比增长20%。'):
            r=process(dict(source=source,rule=dict(keys=[0],value=1,unit=2),text=text))
            self.assertFalse(r['complete'],text)

    def test_bounded_preview_keeps_all_50_problems(self):
        data=dict(source=dict(name='y.csv',columns=['年份','收入','单位'],rows=[['2024','100','万元'],['2025','120','万元']]),rule=dict(keys=[0],value=1,unit=2),
                  text='2025年收入为120万元[R2]，同比增长30%。'*50)
        r=process(data)
        self.assertEqual(r['problem_count'],50)
        self.assertLessEqual(r['preview']['attempted'],8)
        self.assertEqual(sum(bool(e.get('suggestion')) for e in r['entries']),8)
        edits={str(i):dict(original=e['original'],accept=True) for i,e in enumerate(r['entries']) if e.get('suggestion')}
        fixed=process(dict(data,edits=edits))
        self.assertEqual(sum(e['status']=='MATCH' for e in fixed['entries']),58)
        self.assertEqual(fixed['problem_count'],42)
