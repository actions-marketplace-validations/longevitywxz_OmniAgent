import json
import unittest
from fractions import Fraction

from omniagent.calculations import calculate


class CalculationTests(unittest.TestCase):
    def test_basic(self):
        for op, expected in (('sum', '220'), ('mean', '110'), ('yoy', '20'),
                             ('mom', '20'), ('percent', '250/3'), ('diff', '20'),
                             ('max', '120'), ('min', '100')):
            with self.subTest(op=op):
                q = dict(op=op, values=['100','120'], unit='万元', refs=['R1','R2'])
                r = calculate(q)
                self.assertEqual((r['result'], r['status']), (expected, 'CALCULATED'))
                self.assertEqual(r['unit'], '%' if op in ('mom','yoy','percent') else '万元')
                self.assertIn(expected, r['formula'])
                self.assertEqual(r['refs'], q['refs'])
                self.assertEqual(json.loads(json.dumps(r)), r)
                self.assertEqual(calculate(dict(q, claim=expected))['status'], 'MATCH')

    def test_sales_growth(self):
        q = dict(op='yoy', values=['100','120'], unit='万元', claim='25')
        r = calculate(q)
        self.assertEqual(('MISMATCH', '20', '%'), (r['status'], r['result'], r['unit']))
        self.assertIn('(120 - 100) / 100', r['formula'])
        self.assertEqual(calculate(dict(q, claim='20.0'))['status'], 'MATCH')
        self.assertEqual(calculate(dict(q, claim='20', claim_unit='万元'))['status'], 'MISMATCH')
        self.assertEqual(calculate(dict(q, values=[120, 90]))['result'], '-25')
        self.assertEqual(calculate(dict(q, values=[-100, -80]))['result'], '-20')

    def test_conversion(self):
        for a, b, amount, expected in (
            ('元','万元','12000','1.2'), ('亿元','元','1','100000000'),
            ('g','kg','3','0.003'), ('ms','s','2','0.002'),
            ('s','min','1','1/60'), ('km','cm','1','100000'),
            ('kWh','J','1','3600000'), ('W','kW','-250','-0.25'),
            ('MiB','KB','1','1048.576'), ('比值','%','0.21','21'),
        ):
            with self.subTest(a=a,b=b):
                r = calculate(dict(op='convert', values=[amount], unit=a, to_unit=b, claim=expected))
                self.assertEqual((r['status'], r['unit'], r['result']), ('MATCH', b, expected))
                self.assertIn(a, r['formula'])
                self.assertIn(b, r['formula'])
        for a,b in (('kg','元'), ('','m'), ('foo','bar'), ('MB','Mb')):
            with self.assertRaises(ValueError):
                calculate(dict(op='convert',values=[1],unit=a,to_unit=b))

    def test_exact(self):
        self.assertEqual(calculate(dict(op='sum',values=['0.1','0.2'],claim='0.30'))['status'],'MATCH')
        self.assertEqual(calculate(dict(op='mean',values=[0,0,1],claim='0.3333'))['status'],'MISMATCH')
        n = '9'*128+'.'+'1'*128
        self.assertEqual(calculate(dict(op='sum',values=[n,'0'],claim=n))['status'],'MATCH')
        low = '0.'+'0'*127+'1'
        self.assertEqual(calculate(dict(op='sum',values=[n,low],claim=n))['status'],'MISMATCH')
        for i in range(1,64):
            q = dict(op='percent', values=[1,i])
            self.assertEqual(Fraction(calculate(q)['result']), Fraction(100,i))

    def test_groups(self):
        groups = ['华东','华南','华东']
        q = dict(op='group', values=[2,5,4], groups=groups, unit='元')
        for op,n in [('sum',6), ('count',2), ('mean',3), ('max',4), ('min',2)]:
            with self.subTest(op=op):
                r = calculate(dict(q, aggregate=op, claim={'华东':n,'华南':1 if op=='count' else 5}))
                self.assertEqual(r['status'],'MATCH')
                self.assertEqual(r['result']['华东'],str(n))
                self.assertIn('华南',r['formula'])
        self.assertEqual(calculate(dict(q, claim={'华东':6}))['status'],'MISMATCH')
        self.assertEqual(calculate(dict(q, claim={'华东':6,'华南':5,'华西':0}))['status'],'MISMATCH')

    def test_rank_ties(self):
        q = dict(op='rank', values=['4','4','2','4.0','3'])
        r = calculate(dict(q, claim=[1,1,5,1,4]))
        self.assertEqual(r['status'],'MATCH')
        self.assertEqual(r['result'],['1','1','5','1','4'])
        self.assertEqual(calculate(dict(q, order='asc'))['result'],['3','3','1','3','2'])
        self.assertEqual(calculate(dict(q, claim=[1,1]))['status'],'MISMATCH')

    def test_invalid(self):
        bad = [None, {}, dict(op='divide',values=[2,3]), dict(op='sum',values=[]),
               dict(op='sum',values=[1]*2001), dict(op='mom',values=[0,1]),
               dict(op='percent',values=[1,0]), dict(op='sum',values=[1,2],refs=['R1']),
               dict(op='sum',values=[1,2],units=['元','万元']),
               dict(op='sum',values=[1,2],unit='元',units=['万元','万元']),
               dict(op='sum',values=[1,2],units=['元','']),dict(op='diff',values=[1,2,3]),
               dict(op='group',values=[1],groups=[]),dict(op='group',values=[1],groups=['  ']),
               dict(op='group',values=[1],groups=['A'],aggregate='evaluate'),
               dict(op='rank',values=[1],order='lex'),dict(op='sum',values=[1],claim=None),
               dict(op='sum',values=[1],formula='2 + 3')]
        for x in (False,0.1,'1.0e10','1/0','1+1','NaN','9'*129,'1.'+'1'*129,'','1,000'):
            bad.append(dict(op='sum',values=[x]))
        for q in bad:
            with self.subTest(query=str(q)[:90]),self.assertRaises(ValueError):
                calculate(q)

    def test_snapshot(self):
        q = dict(op='sum', values=[1,2], units=['元','元'], refs=['R1','R2'])
        r = calculate(q)
        self.assertEqual(r['unit'],'元')
        q['refs'][0]='R9'
        self.assertEqual(r['refs'],['R1','R2'])
