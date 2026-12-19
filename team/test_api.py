import os
import secrets
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from .api import create
from .store import Store

ORIGIN='https://work.example'
TASK=dict(title='Weekly',source='id,v\na,1',claims='id,v,ref\na,1,1',keys=['id'],value='v',citation='ref')

class TeamChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.db=Store(os.environ.get('OA_TEST_DB') or Path(cls.tmp.name)/'teams.sqlite3',os.getenv('OA_TEST_REDIS'))
        cls.app=create(cls.db,ORIGIN,worker=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def account(self):
        name,pwd=secrets.token_hex(5),secrets.token_urlsafe()
        self.db.account(name,pwd)
        c=TestClient(self.app,base_url=ORIGIN,headers={'origin':ORIGIN})
        response=c.post('/api/login',json=dict(username=name,password=pwd))
        self.assertEqual(response.status_code,200,response.text)
        self.assertIn('HttpOnly',response.headers['set-cookie'])
        self.assertIn('Secure',response.headers['set-cookie'])
        c.headers['x-csrf']=response.json()['csrf']
        return c

    def enqueue(self,c,task=TASK):
        queued=c.post('/api/jobs',json=task)
        self.assertEqual(queued.status_code,200,queued.text)
        return '/api/jobs/'+queued.json()['id']

    def complete(self,c,task=TASK):
        path=self.enqueue(c,task)
        self.assertTrue(self.db.run_once())
        data=c.get(path).json()
        self.assertEqual(data['status'],'done',data)
        return path,data

    def test_workspace_and_cache(self):
        a,b=self.account(),self.account()
        path,data=self.complete(a)
        self.assertTrue(data['result']['allowed'])
        self.assertFalse(data['cached'])
        self.assertTrue(self.complete(a)[1]['cached'])
        self.assertFalse(self.complete(b)[1]['cached'])
        other,changed=self.complete(a,dict(TASK,source='id,v\na,2'))
        self.assertFalse(changed['cached'] or changed['result']['allowed'])
        self.assertEqual(a.post(path+'/compare',json={'other':other.split('/')[-1]}).json()['changed'],1)
        self.assertTrue(a.post(path+'/feedback',json={'verdict':'agree'}).is_success)
        for suffix in ['cancel','delete','retry','feedback','compare']:
            self.assertEqual(b.post(path+'/'+suffix,json={'verdict':'agree'} if suffix=='feedback' else {'other':other.split('/')[-1]} if suffix=='compare' else {}).status_code,404)
        self.assertEqual(b.get(path).status_code,404)
        self.assertEqual(len(b.get('/api/jobs').json()['jobs']),1)
        self.assertEqual(a.get('/api/stats').json()['hits'],1)
        self.assertEqual(a.get(path).json()['feedback']['verdict'],'agree')
        self.assertTrue(a.post(path+'/delete',json={}).is_success)
        self.assertFalse(self.complete(a)[1]['cached'])

    def test_doc(self):
        a,b=self.account(),self.account()
        doc=a.post('/api/docs',json=dict(title='手册',text='销售周报每周一提交。')).json()
        self.assertEqual(b.get('/api/docs').json()['docs'],[])
        for client,matched in [(a,True),(b,False)]:
            self.assertEqual(bool(client.post('/api/search',json={'query':'销售周报'}).json()['hits']),matched)
        for client,code in [(b,404),(a,200)]:
            self.assertEqual(client.post('/api/docs/'+doc['id']+'/delete',json={}).status_code,code)

    def test_permissions(self):
        a=self.account()
        self.assertEqual(a.get('/api/me').headers['cache-control'],'private, no-store')
        self.assertEqual(a.post('/api/jobs',json=TASK,headers={'origin':'https://other.example'}).status_code,403)
        self.assertEqual(a.post('/api/jobs',json=TASK,headers={'x-csrf':'expired'}).status_code,401)
        self.assertEqual(a.post('/api/jobs',json=dict(TASK,owner='admin')).status_code,422)
        self.assertEqual(a.post('/api/jobs',json=dict(TASK,source='x'*262145)).status_code,413)
        self.assertEqual(a.post('/api/logout',json={}).status_code,200)
        self.assertEqual(a.get('/api/me').status_code,401)

    def test_recovery_and_limits(self):
        a=self.account()
        path=self.enqueue(a)
        self.assertEqual(a.post(path+'/cancel',json={}).json()['status'],'cancelled')
        retry=a.post(path+'/retry',json={}).json()['id']
        with self.db.tx() as sql:
            sql("UPDATE jobs SET status='running' WHERE id=?",retry)
        self.db.recover()
        self.assertTrue(self.db.run_once())
        self.assertEqual(a.get('/api/jobs/'+retry).json()['status'],'done')
        paths=[self.enqueue(a) for _ in range(5)]
        self.assertEqual(a.post('/api/jobs',json=TASK).status_code,429)
        for p in paths:
            self.assertTrue(a.post(p+'/cancel',json={}).is_success)

    def test_fixtures(self):
        a=self.account()
        data=a.get('/api/catalog').json()
        self.assertEqual(len(data['tools']),6)
        self.assertIn('zh',data['prompts'][0]['preview'])
        self.assertEqual(a.post('/api/benchmark',json={}).json()['passed'],4)

    def test_expiry(self):
        a=self.account()
        path,_=self.complete(a)
        with self.db.tx() as sql:
            sql('UPDATE jobs SET valid_until=0 WHERE id=?',path.split('/')[-1])
        self.assertFalse(self.complete(a)[1]['cached'])
        who=a.get('/api/me').json()['username']
        self.db.account(who,secrets.token_urlsafe(),replace=True)
        self.assertEqual(a.get('/api/me').status_code,401)
