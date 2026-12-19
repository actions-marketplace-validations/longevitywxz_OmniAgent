import base64
from hashlib import sha256
import json
import secrets
import unittest

from . import test_api
from .deliveries import _decode
from fastapi import HTTPException


BASE = '/api/deliveries'


def b64(raw):
    return base64.b64encode(raw).decode()


def fixture(qty=3):
    p = dict(schema='oa-delivery/1',sources=dict(orders='o.csv',rates='r.csv'),join=['key'],
             group=['region'],left='quantity',right='price',unit='currency')
    src = dict(orders=f'key,region,quantity\nB,West,{qty}\n'.encode(),
               rates=b'key,price,currency\nB,2,CNY\n')
    data = dict(policy=b64(json.dumps(p).encode()),**{k:b64(v) for k,v in src.items()})
    result = dict(schema=p['schema'],sources={k:sha256(v).hexdigest() for k,v in src.items()},
                  rows=[dict(group=['West'],total=str(qty*2),unit='CNY',refs=[[1,1]])])
    files = {
        'report.json': b64(json.dumps(result).encode()),
        'report.csv': b64(f'group,total,unit,refs\nWest,{qty*2},CNY,1:1\n'.encode()),
        'report.md': b64(('| group | total | unit | refs |\n| --- | --- | --- | --- |\n'
                         f'| West | {qty*2} | CNY | 1:1 |\n').encode())
    }
    return data,files


class TeamDelivery(unittest.TestCase):
    account = test_api.TeamChecks.account
    setUpClass = classmethod(test_api.TeamChecks.setUpClass.__func__)
    tearDownClass = classmethod(test_api.TeamChecks.tearDownClass.__func__)

    def test_binding_drift_history_and_removal(self):
        a,b = self.account(), self.account()
        host,files = fixture()
        record = a.post(BASE+'/bind',json=host).json()
        pin = record['task_sha']
        did = record['id']
        path = BASE+'/'+did+'/delete'
        bound = a.get(BASE).json()['items'][0]
        self.assertEqual((bound['task_sha'],bound['checks'],bound['latest']),(pin,0,None))
        candidate = dict(host,id=did,files=files)
        self.assertEqual(b.get(BASE).json()['items'],[])
        self.assertEqual(b.post(BASE+'/check',json=candidate).status_code,404)
        self.assertEqual(b.post(path,json={}).status_code,404)
        check = a.post(BASE+'/check',json=candidate).json()
        self.assertTrue(check['allowed'])
        self.assertEqual(check['task_sha'],pin)
        changed,consistent = fixture(4)
        stale = a.post(BASE+'/check',json=dict(changed,id=did,files=consistent)).json()
        self.assertFalse(stale['allowed'])
        self.assertEqual(stale['code'],'TASK_CHANGED')
        edited = {**files,'report.csv':consistent['report.csv']}
        issue = a.post(BASE+'/check',json=dict(candidate,files=edited)).json()
        self.assertFalse(issue['allowed'])
        row = a.get(BASE).json()['items'][0]
        self.assertEqual(set(row),{'id','task_sha','created','checks','latest'})
        self.assertEqual(row['checks'],3)
        self.assertEqual(row['latest'],{k:issue[k] for k in ['allowed','code','bundle_sha']})
        self.assertTrue(a.post(path,json={}).is_success)
        self.assertEqual(a.post(BASE+'/check',json=candidate).status_code,404)

    def test_limits(self):
        a=self.account()
        host,_=fixture()
        for bad in [{'extra':True},{'policy':'!!!!'},{'orders':b64(b'bad\n')}]:
            self.assertEqual(a.post(BASE+'/bind',json={**host,**bad}).status_code,422)
        for size in (65536,1048576):
            self.assertEqual(len(_decode(b64(b'X'*size),size)),size)
            with self.assertRaises(HTTPException) as error:
                _decode(b64(b'X'*(size+1)),size)
            self.assertEqual(error.exception.status_code,413)
        name=a.get('/api/me').json()['username']
        with self.db.tx() as sql:
            for i in range(50):
                sql('INSERT INTO delivery_tasks(id,owner,task_sha,created) VALUES(?,?,?,?)',
                    secrets.token_hex(16),name,'0'*64,i)
        self.assertEqual(a.post(BASE+'/bind',json=host).status_code,429)
