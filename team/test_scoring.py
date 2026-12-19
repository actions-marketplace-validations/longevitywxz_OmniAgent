import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import test_api
from .api import create
from .store import Store
from .gateway import evaluate,score


class Scoring(unittest.TestCase):
    def test_exact_preserved(self):
        self.assertTrue(score(' 15\n','15')['ok'])
        self.assertFalse(score('15.0','15')['ok'])
        self.assertFalse(score('15','15',error=True)['ok'])

    def test_numbers(self):
        self.assertTrue(score('+015.000','15','number')['ok'])
        self.assertFalse(score('0.123456789123456789','0.123456789123456788','number')['ok'])
        for item,ref in [('7 + 8 = 15','15'),('A = 68','68'),('15 kg','15'),('1e2','100'),
                         ('NaN','1'),('1,000','1000'),('1'*129,'1')]:
            row=score(item,ref,'number')
            self.assertFalse(row['ok'] or row['format_ok'],item)

    def test_units(self):
        for value in ('kg','万元','%','m/s','°C','mg/L'):
            self.assertTrue(score('12.000 '+value,'12'+value,'unit')['ok'])
        row=score('12 g','12kg','unit')
        self.assertTrue(row['format_ok'] and row['number_equal'])
        self.assertFalse(row['unit_equal'] or row['ok'])
        self.assertFalse(score('12 KG','12 kg','unit')['ok'])
        self.assertFalse(score('12','12 kg','unit')['format_ok'])

    def test_json(self):
        a='{"a":true,"b":[1,2]}'
        self.assertTrue(score('{"b":[1,2],"a":true}',a,'json')['ok'])
        self.assertFalse(score('{"a":1,"b":[1,2]}',a,'json')['structure_ok'])
        self.assertFalse(score('{"a":true,"b":[1.0,2]}',a,'json')['ok'])
        self.assertFalse(score('{"a":true,"b":[2,1]}',a,'json')['ok'])
        for x in ['{"a":0,"a":1}','[NaN]','1','[Infinity]','[1]\nextra']:
            self.assertFalse(score(x,'[]','json')['format_ok'],x)

    def test_batch_preflight(self):
        cases=[SimpleNamespace(prompt='x',expected='15'),SimpleNamespace(prompt='y',expected='N/A')]
        with patch('team.gateway.invoke') as invoke:
            with self.assertRaises(ValueError):
                evaluate({'model':None},['model'],cases,'number')
            invoke.assert_not_called()


class ApiScoring(unittest.TestCase):
    account=test_api.TeamChecks.account

    def test_modes_and_history(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,OA_MODELS_FILE=''):
            self.db=Store(Path(folder)/'team.sqlite3')
            self.app=create(self.db,test_api.ORIGIN,worker=False)
            a=self.account()
            body=dict(models=['echo'],cases=[dict(prompt='15.0',expected='15')])
            self.assertEqual(a.post('/api/evaluate',json=body).json()['passed'],0)
            self.assertEqual(a.post('/api/evaluate',json=dict(body,mode='unit')).status_code,422)
            result=a.post('/api/evaluate',json=dict(body,mode='number')).json()
            self.assertEqual((result['passed'],result['format_passed'],result['exact_passed']),(1,1,0))
            history=a.get('/api/evaluations').json()['runs']
            self.assertEqual(sorted(r['mode'] for r in history),['exact','number'])
