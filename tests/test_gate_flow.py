import asyncio
from pathlib import Path
import tempfile
import unittest

from omniagent.flow import run,Store,Limits,Step
from tests.test_gate import gate,good


class Agent:
    def __init__(self,repair=True):self.calls=[];self.fixed=repair
    async def generate(self,context):self.calls.append('generate');return Step(good('2'))
    async def retrieve(self,context):self.calls.append('retrieve');return Step(context['host_evidence'])
    async def repair(self,context):self.calls.append('repair');return Step(good('1' if self.fixed else '2'))


class FlowChecks(unittest.IsolatedAsyncioTestCase):
    def setUp(self):self.store=Store(':memory:')
    def tearDown(self):self.store.close()

    async def test_generate_retrieve_repair_verify_handoff_and_trace(self):
        observed=[];agent=Agent();checker=gate()
        result=await run(checker,agent,store=self.store,task_id='test',on_event=observed.append)
        self.assertEqual((result['status'],result['code']),('DELIVERED','MATCH'))
        self.assertEqual(agent.calls,['generate','retrieve','repair'])
        self.assertEqual((result['cost'],result['attempts']),(3,2))
        names=[e['event'] for e in result['trace']]
        self.assertIn('delivery_committed',names);self.assertEqual(names.count('verify'),2)
        self.assertTrue(all(e['task_id']=='test' and e['step_id'] and e['policy_sha']==checker.policy_sha for e in observed))
        self.assertTrue(checker.check(result['output']).allowed)

    async def test_idempotent_delivery_returns_verified_artifact_without_callbacks(self):
        first=await run(gate(),Agent(),store=self.store,task_id='repeat')
        agent=Agent();second=await run(gate(),agent,store=self.store,task_id='repeat')
        self.assertEqual(second['code'],'ALREADY_DELIVERED');self.assertEqual(agent.calls,[])
        self.assertEqual(first['output'],second['output'])
        second['output'][0]['ref']='2'
        third=await run(gate(),agent,store=self.store,task_id='repeat')
        self.assertEqual(third['output'][0]['ref'],'1')
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM gate_deliveries').fetchone()[0],1)

    async def test_repeated_error_max_attempts_steps_and_cost(self):
        cases=[(Limits(),'REPEATED_ERROR'),(Limits(max_attempts=1),'MAX_ATTEMPTS'),
               (Limits(max_steps=1),'MAX_STEPS'),(Limits(max_cost=1),'MAX_COST')]
        for index,(limits,code) in enumerate(cases):
            result=await run(gate(),Agent(repair=False),store=self.store,task_id='limit'+str(index),limits=limits)
            self.assertEqual((result['status'],result['code'],result['output']),('REVIEW',code,None))

    async def test_callback_timeout_and_overreported_cost_never_deliver(self):
        class Slow(Agent):
            async def generate(self,context):await asyncio.sleep(.1);return Step(good())
        result=await run(gate(),Slow(),store=self.store,task_id='slow',limits=Limits(timeout_seconds=.02))
        self.assertEqual(result['code'],'TIMEOUT');self.assertIsNone(result['output'])
        class Expensive(Agent):
            async def generate(self,context):return Step(good(),100)
        result=await run(gate(),Expensive(),store=self.store,task_id='expensive')
        self.assertEqual(result['code'],'MAX_COST');self.assertEqual(result['cost'],100)

    async def test_persistent_pause_restore_and_config_mismatch(self):
        runtime=Path(__file__).resolve().parents[1]/'examples'/'agent_gate'/'.runtime'
        runtime.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=runtime) as temp:
            path=Path(temp)/'flow.sqlite'
            first=await run(gate(),Agent(),store=path,task_id='persist',run_id='persist-run',pause_after=3)
            self.assertEqual(first['status'],'PAUSED')
            mismatch=await run(gate(),Agent(),store=path,task_id='persist',run_id='persist-run',limits=Limits(max_cost=10))
            self.assertEqual(mismatch['code'],'RESUME_CONFIG_MISMATCH')
            agent=Agent();last=await run(gate(),agent,store=path,task_id='persist',run_id='persist-run')
            self.assertEqual(last['status'],'DELIVERED');self.assertNotIn('generate',agent.calls)

    async def test_human_review_is_explicit_and_reverified(self):
        limits=Limits(max_attempts=1);first=await run(gate(),Agent(),store=self.store,task_id='review',limits=limits)
        resumed=await run(gate(),Agent(),store=self.store,task_id='review',limits=limits,run_id=first['run_id'])
        self.assertEqual(resumed['status'],'REVIEW')
        bad=await run(gate(),Agent(),store=self.store,task_id='review',limits=limits,run_id=first['run_id'],review_records=good('2'))
        self.assertEqual(bad['code'],'HUMAN_REVIEW_REJECTED')
        fixed=await run(gate(),Agent(),store=self.store,task_id='review',limits=limits,run_id=first['run_id'],review_records=good())
        self.assertEqual(fixed['status'],'DELIVERED')
        self.assertTrue(any(e['event']=='human_review' for e in fixed['trace']))

    async def test_cancelled_callback_requires_review_not_silent_reexecution(self):
        started=asyncio.Event()
        class Interrupted(Agent):
            async def generate(self,context):started.set();await asyncio.sleep(20);return Step(good())
        task=asyncio.create_task(run(gate(),Interrupted(),store=self.store,task_id='interrupt',run_id='interrupt-run'))
        await started.wait();task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        agent=Agent();resumed=await run(gate(),agent,store=self.store,task_id='interrupt',run_id='interrupt-run')
        self.assertEqual(resumed['code'],'INTERRUPTED_STEP_UNCERTAIN');self.assertEqual(agent.calls,[])

    async def test_same_run_is_leased_and_observer_cannot_change_state(self):
        started=asyncio.Event();release=asyncio.Event()
        class Pausing(Agent):
            async def generate(self,context):started.set();await release.wait();return Step(good())
        task=asyncio.create_task(run(gate(),Pausing(),store=self.store,task_id='lease',run_id='lease-run'))
        await started.wait()
        duplicate=await run(gate(),Agent(),store=self.store,task_id='lease',run_id='lease-run')
        self.assertEqual(duplicate['code'],'RUN_BUSY');release.set()
        self.assertEqual((await task)['status'],'DELIVERED')

    async def test_invalid_agent_result_and_observer_exception_fail_safe(self):
        class Bad(Agent):
            async def generate(self,context):return Step(good(),True)
        result=await run(gate(),Bad(),store=self.store,task_id='bad-agent')
        self.assertEqual(result['code'],'AGENT_ERROR')
        def broken(event):raise ValueError('Observer failure')
        result=await run(gate(),Agent(),store=self.store,task_id='observed',on_event=broken)
        self.assertEqual(result['status'],'DELIVERED')

    async def test_tampered_saved_artifact_is_rechecked_on_replay(self):
        await run(gate(),Agent(),store=self.store,task_id='tampered')
        self.store.db.execute("UPDATE gate_deliveries SET output=?",('[{"fake":"value"}]',))
        result=await run(gate(),Agent(),store=self.store,task_id='tampered')
        self.assertEqual(result['code'],'STORED_ARTIFACT_INVALID');self.assertIsNone(result['output'])

    async def test_zero_budget_and_slow_async_observer_respect_limits(self):
        agent=Agent()
        result=await run(gate(),agent,store=self.store,task_id='zero',limits=Limits(max_cost=0))
        self.assertEqual(result['code'],'MAX_COST');self.assertEqual(agent.calls,[])
        async def slow_observer(event):await asyncio.sleep(.1)
        agent=Agent()
        result=await run(gate(),agent,store=self.store,task_id='observer-timeout',limits=Limits(timeout_seconds=.02),on_event=slow_observer)
        self.assertEqual(result['code'],'TIMEOUT');self.assertEqual(agent.calls,[])

    async def test_concurrent_runs_have_only_one_delivery_commit(self):
        release=asyncio.Event();started=[]
        class Concurrent(Agent):
            async def generate(self,context):
                started.append(context['run_id'])
                if len(started)==2:release.set()
                await release.wait();return Step(good())
        a,b=await asyncio.gather(run(gate(),Concurrent(),store=self.store,task_id='concurrent'),
                                 run(gate(),Concurrent(),store=self.store,task_id='concurrent'))
        self.assertEqual({a['code'],b['code']},{'MATCH','ALREADY_DELIVERED'})
        commits=sum(e['event']=='delivery_committed' for r in (a,b) for e in r['trace'])
        self.assertEqual(commits,1)
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM gate_deliveries').fetchone()[0],1)

    async def test_invalid_manual_input_and_corrupt_json_never_pass(self):
        limits=Limits(max_attempts=1)
        first=await run(gate(),Agent(),store=self.store,task_id='manual-json',limits=limits)
        result=await run(gate(),Agent(),store=self.store,task_id='manual-json',limits=limits,
                         run_id=first['run_id'],review_records=object())
        self.assertEqual(result['code'],'INVALID_REVIEW_INPUT')
        await run(gate(),Agent(),store=self.store,task_id='broken-json')
        self.store.db.execute("UPDATE gate_deliveries SET output='bad-json' WHERE task='broken-json'")
        result=await run(gate(),Agent(),store=self.store,task_id='broken-json')
        self.assertEqual(result['code'],'STORED_ARTIFACT_INVALID')

    async def test_observability_tracer_is_optional_and_local(self):
        names=[]
        class Span:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def set_attribute(self,key,value):pass
        class Tracer:
            def start_as_current_span(self,name):names.append(name);return Span()
        result=await run(gate(),Agent(),store=self.store,task_id='trace',tracer=Tracer())
        self.assertEqual(result['status'],'DELIVERED')
        self.assertIn('omniagent.final_verify',names)
        self.assertTrue(all('duration_ms' in e for e in result['trace'] if e['event'] in ('verify','final_verify')))

    async def test_requested_observer_deadline_does_not_start_agent(self):
        async def observer(event):
            if event['event']=='generate_requested':await asyncio.sleep(.2)
        agent=Agent()
        result=await run(gate(),agent,store=self.store,task_id='request-deadline',
                         limits=Limits(timeout_seconds=.03),on_event=observer)
        self.assertEqual(result['code'],'TIMEOUT')
        self.assertEqual(agent.calls,[])
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM gate_deliveries').fetchone()[0],0)

    async def test_observer_cancellation_cleanup_does_not_extend_flow_deadline(self):
        import time
        async def observer(event):
            if event['event']=='generate_requested':
                try:await asyncio.sleep(1)
                except asyncio.CancelledError:await asyncio.sleep(.15)
        agent=Agent();started=time.monotonic()
        result=await run(gate(),agent,store=self.store,task_id='observer-cleanup',
                         limits=Limits(timeout_seconds=.03),on_event=observer)
        self.assertLess(time.monotonic()-started,.12)
        self.assertEqual((result['code'],agent.calls),('TIMEOUT',[]))

    async def test_final_observer_deadline_cannot_commit_delivery(self):
        class Correct(Agent):
            async def generate(self,context):self.calls.append('generate');return Step(good())
        async def observer(event):
            if event['event']=='final_verify':await asyncio.sleep(.2)
        result=await run(gate(),Correct(),store=self.store,task_id='final-deadline',
                         limits=Limits(timeout_seconds=.03),on_event=observer)
        self.assertEqual((result['code'],result['output']),('TIMEOUT',None))
        self.assertEqual(self.store.db.execute('SELECT count(*) FROM gate_deliveries').fetchone()[0],0)

    async def test_retrieve_and_repair_observer_expiry_does_not_start_next_call(self):
        for phase,expected in [('retrieve_requested',['generate']),('repair_requested',['generate','retrieve'])]:
            async def observer(event):
                if event['event']==phase:await asyncio.sleep(.2)
            agent=Agent()
            result=await run(gate(),agent,store=self.store,task_id=phase,
                             limits=Limits(timeout_seconds=.04),on_event=observer)
            self.assertEqual(result['code'],'TIMEOUT')
            self.assertEqual(agent.calls,expected)
            self.assertEqual(result['cost'],len(expected))
