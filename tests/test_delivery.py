import copy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from omniagent.delivery import bind_task, inspect_bytes, inspect_delivery


POLICY = dict(schema='oa-delivery/1', sources=dict(orders='orders.csv', rates='rates.csv'),
              join=['id', 'version'], group=['zone'], left='qty', right='rate', unit='unit')
SOURCES = {
    'orders': b'id,version,zone,qty,ignored\nA,v2,West,0.1,"two\nlines"\nA,v1,East,2,x\nB,v2,East,-1,x\n',
    'rates': b'unit,version,id,rate\nUSD,v2,B,+2\nCNY,v2,A,0.2\nUSD,v1,A,2.50\n'
}
ROWS = [
    dict(group=['East'], total='3', unit='USD', refs=[[2, 3], [3, 1]]),
    dict(group=['West'], total='0.02', unit='CNY', refs=[[1, 2]])
]


def report(sources=SOURCES):
    return dict(schema='oa-delivery/1', sources={k: sha256(v).hexdigest() for k,v in sources.items()},
                rows=copy.deepcopy(ROWS))


FILES = {
    'report.json': json.dumps(report()).encode(),
    'report.csv': b'group,total,unit,refs\nEast,3,USD,2:3;3:1\nWest,0.02,CNY,1:2\n',
    'report.md': b'| group | total | unit | refs |\n| --- | --- | --- | --- |\n'
                 b'| East | 3 | USD | 2:3;3:1 |\n| West | 0.02 | CNY | 1:2 |\n',
}


class DeliveryTests(unittest.TestCase):
    def test_shipping_example_and_drift(self):
        import omniagent.delivery as module
        base = Path(__file__).resolve().parents[1]/'examples'/'delivery'
        args = base/'policy.json', base/'bundle'
        decision = inspect_delivery(*args)
        self.assertTrue(decision['allowed'],decision)
        raw = module._snapshot(*args)
        changed = {**raw[2],'report.csv':raw[2]['report.csv']+b'changed'}
        with patch.object(module,'_snapshot',side_effect=[raw,(raw[0],raw[1],changed)]):
            self.assertEqual(inspect_delivery(*args)['code'],'CHANGED_DURING_CHECK')

    def test_large_decimal_and_signed_zero(self):
        sources = dict(orders=b'id,version,zone,qty,x\nA,1,T,999999999999999999.99999999,U\nB,2,V,-0,U\n',
                       rates=b'id,version,rate,unit\nA,1,0.00000001,CNY\nB,2,+10,CNY\n')
        obj = report(sources)
        obj['rows'] = [dict(group=['T','U'],total='9999999999.9999999999999999',unit='CNY',refs=[[1,1]]),
                       dict(group=['V','U'],total='0',unit='CNY',refs=[[2,2]])]
        files = {
            'report.json':json.dumps(obj).encode(),
            'report.csv':b'group,total,unit,refs\nT / U,9999999999.9999999999999999,CNY,1:1\nV / U,0,CNY,2:2\n',
            'report.md':b'| group | total | unit | refs |\n| --- | --- | --- | --- |\n'
                        b'| T / U | 9999999999.9999999999999999 | CNY | 1:1 |\n| V / U | 0 | CNY | 2:2 |\n'
        }
        policy = dict(POLICY,group=['zone','x'])
        result = inspect_bytes(policy,sources,files)
        self.assertTrue(result['allowed'],result)
        modified = {k:v.replace(b'9999999999.9999999999999999',b'10000000000') for k,v in files.items()}
        self.assertEqual(len(inspect_bytes(policy,sources,modified)['issues']),3)

    def reject(self, policy=POLICY, sources=SOURCES, files=FILES, **kwargs):
        d = inspect_bytes(policy, sources, files, **kwargs)
        self.assertFalse(d['allowed'])
        self.assertTrue(d['issues'][0]['reason'])
        self.assertNotIn('output', d)

    def test_valid_and_binding(self):
        decision = inspect_bytes(POLICY, SOURCES, FILES)
        self.assertTrue(decision['allowed'], decision)
        self.assertEqual((decision['groups'],decision['records']), (2,3))
        self.assertEqual(decision['source_sha'],report()['sources'])
        task = decision['task_sha']
        self.assertEqual(bind_task(POLICY,SOURCES),task)
        with self.assertRaises(ValueError):
            bind_task(POLICY,{})
        alt = {k: v.replace(b'\n', b'\r\n') for k,v in FILES.items()}
        again = inspect_bytes(json.dumps(POLICY).encode(), SOURCES, alt, expected_task_sha=task)
        self.assertTrue(again['allowed'])
        self.assertNotEqual(again['bundle_sha'],decision['bundle_sha'])
        self.reject(dict(POLICY, join=['version','id']), expected_task_sha=task)
        changed = dict(SOURCES, orders=SOURCES['orders'].replace(b'ignored', b'unused'))
        self.reject(sources=changed)
        self.reject(sources=changed, files={**FILES,'report.json':json.dumps(report(changed)).encode()},
                    expected_task_sha=task)

    def test_missing_extra_and_single_file_edits(self):
        self.reject(files=dict(FILES, draft=b'unverified'))
        for name in FILES:
            with self.subTest(name=name):
                self.reject(files={k:v for k,v in FILES.items() if k!=name})
                for raw in [FILES[name].replace(b'0.02', b'0.03'), FILES[name]+b'Extra', b'\xff']:
                    self.reject(files={**FILES,name:raw})
        self.reject(files={k: v.replace(b'0.02', b'0.03') for k,v in FILES.items()})
        self.reject(files={k: v.replace(b'CNY', b'EUR') for k,v in FILES.items()})
        self.reject(files={**FILES,'report.md':FILES['report.md'].replace(b'2:3;3:1',b'2:1;3:3')})

    def test_json_type_and_reference_integrity(self):
        for refs in ([[True,2]], [[1.0,2]], [[1,1]], [], [[1,2],[1,2]]):
            d = report()
            d['rows'][1]['refs'] = refs
            self.reject(files={**FILES,'report.json':json.dumps(d).encode()})
        for name,value in [('total',3),('total','3.0'),('group',['East','']),('note','OK')]:
            d = report()
            d['rows'][0][name] = value
            self.reject(files={**FILES,'report.json':json.dumps(d).encode()})
        for rows in (ROWS[:-1], ROWS[::-1], ROWS*2):
            d = dict(report(),rows=rows)
            self.reject(files={**FILES,'report.json':json.dumps(d).encode()})
        self.reject(files={**FILES,'report.json':b'{"rows":[],'+FILES['report.json'][1:]})
        self.reject(b'{"left":"fake",'+json.dumps(POLICY).encode()[1:])

    def test_bad_inputs(self):
        for wrong in [[], None, {}, b'', b'{}', dict(POLICY,join=[]), dict(POLICY,unit='rate'),
                      dict(POLICY,group=['id']), dict(POLICY,extra='extra'),
                      dict(POLICY,sources=dict(orders='../orders.csv',rates='rates.csv'))]:
            self.reject(policy=wrong)
        for a,b in [(b'A,v1',b'A,v2'),(b'A,v1',b'C,v1'),(b'zone,qty',b'zone,ZONE'),
                    (b',East,',b', East,'),(b',East,',b',=East,'),(b',East,',b',N/A,'),
                    (b'0.1,',b'1e-1,'),(b'0.1,',b'0.100000000,')]:
            self.reject(sources=dict(SOURCES,orders=SOURCES['orders'].replace(a,b)))
        self.reject(sources=dict(SOURCES,rates=SOURCES['rates'].replace(b'USD,v1',b'GBP,v1')))
        self.reject(sources=dict(SOURCES, orders=b'x'*(1024*1024+1)))
        self.reject(files={'report.csv':None,'report.json':b'','report.md':b''})

    def test_paths_and_cli(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            policy = root/'host.json'
            policy.write_text(json.dumps(POLICY),encoding='utf8')
            for name,raw in SOURCES.items():
                (root/POLICY['sources'][name]).write_bytes(raw)
            bundle = root/'out'
            bundle.mkdir()
            for name,raw in FILES.items():
                (bundle/name).write_bytes(raw)
            def invoke():
                result = subprocess.run([sys.executable,'-S','-B','-m','omniagent.delivery',
                                         '--policy', str(policy),'--bundle',str(bundle)],
                                        capture_output=True,timeout=15)
                return result.returncode, json.loads(result.stdout)['allowed']
            self.assertEqual(invoke(),(0,True))
            (bundle/'extra').mkdir()
            self.assertFalse(inspect_delivery(policy,bundle)['allowed'])
            (bundle/'extra').rmdir()
            (bundle/'report.md').write_bytes(b'incorrect')
            self.assertEqual(invoke(),(1,False))
            (bundle/'report.md').unlink()
            self.assertFalse(inspect_delivery(policy,bundle)['allowed'])
            policy.unlink()
            self.assertFalse(inspect_delivery(policy,bundle)['allowed'])
