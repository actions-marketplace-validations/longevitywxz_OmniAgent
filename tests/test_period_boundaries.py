import unittest

from studio.desk import process


class PeriodBoundaries(unittest.TestCase):
    def check(self, name, text):
        return process(dict(
            source=dict(name='service.csv', columns=['网点','年份','接待量','单位'],
                        rows=[[name,'2023','310','人'],[name,'2024','372','人']]),
            rule=dict(keys=[0,1],value=2,unit=3),text=text))

    def test_name_next_to_a_year(self):
        for name in ['南站','北区','客运一组']:
            with self.subTest(name=name):
                r=self.check(name,f'{name}2024年接待量为372人[R2]。')
                self.assertTrue(r['complete'],r)
                self.assertEqual(r['entries'][0]['fields'][0]['claim'],name)

    def test_no_partial_identifier_or_unrelated_prefix(self):
        for name, other in [('北区','北区8'),('X','X1'),('A','XA'),('北区','南区')]:
            with self.subTest(name=name, other=other):
                self.assertFalse(self.check(name,f'{other}2024年接待量为372人[R2]。')['complete'])

    def test_wrong_reference_and_denial_stay_open(self):
        for text in ['北区2024年接待量为372人[R1]。','北区2024年接待量并非372人[R2]。']:
            self.assertFalse(self.check('北区',text)['complete'])
