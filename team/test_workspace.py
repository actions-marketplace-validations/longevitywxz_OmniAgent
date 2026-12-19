import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from . import test_api
from .api import create
from .research import reconcile
from .store import Store
from .gateway import routes


class Workspace(unittest.TestCase):
    account=test_api.TeamChecks.account
    complete=test_api.TeamChecks.complete
    enqueue=test_api.TeamChecks.enqueue

    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.db=Store(os.getenv('OA_TEST_DB') or Path(cls.tmp.name)/'teams.sqlite3',os.getenv('OA_TEST_REDIS'))
        with patch.dict(os.environ,OA_MODELS_FILE=''):
            cls.app=create(cls.db,test_api.ORIGIN,worker=False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_roles(self):
        a,b=self.account(),self.account()
        who=b.get('/api/me').json()['username']
        project=a.post('/api/projects',json=dict(org='ops',title='review')).json()['id']
        path='/api/projects/'+project
        job=self.complete(b)[0].split('/')[-1]
        share=lambda client: client.post(path+'/publish',json={'job':job}).status_code
        def role(r):
            return a.post(path+'/members',json=dict(username=who,role=r)).status_code
        self.assertEqual(share(a),404)
        self.assertEqual(share(b),404)
        self.assertEqual(role('viewer'),200)
        self.assertEqual(share(b),403)
        self.assertEqual(role('editor'),200)
        self.assertEqual(share(b),200)
        self.assertEqual(share(b),409)
        summary=a.get('/api/projects').json()['projects'][0]['reports'][0]
        self.assertEqual(set(summary),{'title','passed','total','author','id','created'})
        self.assertEqual(role('remove'),200)
        self.assertEqual(b.get('/api/projects').json()['projects'],[])
        self.assertEqual(share(b),404)
        self.assertTrue(a.post(path+'/reports/'+summary['id']+'/delete',json={}).is_success)

    def test_same_second_activity(self):
        a,b=self.account(),self.account()
        who=b.get('/api/me').json()['username']
        with patch('team.workspace.time.time_ns',return_value=1800000000000000000):
            pid=a.post('/api/projects',json=dict(org='lab',title='example')).json()['id']
            for role in ['viewer','editor','remove']:
                self.assertTrue(a.post('/api/projects/'+pid+'/members',json=dict(username=who,role=role)).is_success)
        events=a.get('/api/projects').json()['projects'][0]['events']
        self.assertEqual([e['action'].split()[-1] for e in events],['remove','editor','viewer','创建项目'])
        self.assertEqual([e['created'] for e in events],[1800000000]*4)

    def test_models(self):
        a,b=self.account(),self.account()
        batch=dict(models=['echo','upper'],cases=[dict(prompt='abc',expected='ABC')])
        self.assertEqual(a.post('/api/evaluate',json=batch).json()['passed'],1)
        run=a.get('/api/evaluations').json()['runs'][0]
        self.assertEqual(len(run['rows']),2)
        path='/api/evaluations/'+run['id']+'/delete'
        self.assertEqual(b.post(path,json={}).status_code,404)
        self.assertEqual(b.get('/api/models').json()['usage'],[])
        self.assertTrue(a.post(path,json={}).is_success)
        self.assertEqual(a.post('/api/evaluate',json=dict(batch,models=['unknown'])).status_code,422)
        self.assertEqual(a.post('/api/vision',json=dict(image='a',mode='vlm')).status_code,403)

    def test_admin_endpoint(self):
        location=Path(self.tmp.name)/'models.json'
        location.write_text(json.dumps({'test':dict(provider='openai',endpoint='http://nonlocal.invalid',model='test')}))
        with patch.dict(os.environ,OA_MODELS_FILE=str(location)):
            with self.assertRaises(ValueError):
                routes()

    def test_queue_fencing(self):
        a=self.account()
        path=self.enqueue(a)
        from . import store
        real=store.verify
        def late(payload):
            with self.db.tx() as sql:
                sql('UPDATE leases SET until_time=0 WHERE job=?',path.split('/')[-1])
            with patch.object(store,'verify',real):
                self.assertTrue(self.db.run_once())
            return {'bad':'late delivery'}
        with patch.object(store,'verify',late):
            self.assertTrue(self.db.run_once())
        self.assertTrue(a.get(path).json()['result']['allowed'])

    def test_worker_limit(self):
        a=self.account()
        path=self.enqueue(a)
        for _ in range(3):
            self.assertTrue(self.db.claim())
            self.assertIsNone(self.db.claim())
            with self.db.tx() as sql:
                sql('UPDATE leases SET until_time=0 WHERE job=?',path.split('/')[-1])
        self.db.recover()
        self.assertEqual(a.get(path).json()['status'],'failed')

    def test_feedback(self):
        a=self.account()
        for verdict in ['agree','disagree']:
            path,_=self.complete(a)
            self.assertTrue(a.post(path+'/feedback',json={'verdict':verdict}).is_success)
        self.assertEqual(a.post('/api/calibration',json={}).json()['duplicates'],1)
        self.assertEqual(a.get('/api/trial').json()['feedback'],2)

    def test_paper(self):
        raw='model,version,seed,score\nA,v1,5,2\nA,v1,6,4'
        report='|model|version|mean|std|\n|---|---|---|---|\nA|v1|3.0|1.41'
        self.assertEqual(reconcile(raw,report)['passed'],1)
        self.assertEqual(reconcile(raw,report.replace('1.41','1'))['passed'],0)
        self.assertEqual(reconcile(raw,report.replace('v1','v2'))['total'],2)
        with self.assertRaises(ValueError):
            reconcile(raw.replace(',6,',',05,'),report)
        with self.assertRaises(ValueError):
            reconcile(raw,report+'\nA|v1|3.0|1.41')
