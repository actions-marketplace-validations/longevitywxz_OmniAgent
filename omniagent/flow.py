"""Durable local generate/retrieve/repair/verify/handoff state machine.

Handoff means an atomic verified local artifact, never an external send.
Agent methods are cooperative async callbacks, not arbitrary code sandboxes.
"""
import asyncio
from dataclasses import asdict,dataclass
import inspect
import math
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

from .policy import canonical,digest,parse


@dataclass(frozen=True)
class Limits:
    max_attempts:int=3
    max_steps:int=9
    max_cost:int=9
    timeout_seconds:float=60
    same_error_limit:int=2
    step_cost:int=1
    def __post_init__(self):
        for name in ('max_attempts','max_steps','max_cost','same_error_limit','step_cost'):
            number=getattr(self,name)
            minimum=0 if name in ('max_steps','max_cost') else 1
            if type(number) is not int or not minimum<=number<=10000:raise ValueError('执行限制须为范围内的整数。')
        if (type(self.timeout_seconds) not in (int,float) or not math.isfinite(self.timeout_seconds)
                or not 0<self.timeout_seconds<=86400):raise ValueError('超时须为最多86400秒的有限正数。')


@dataclass(frozen=True)
class Step:
    payload:object
    cost:int=1


class Store:
    def __init__(self,path):
        self.path=str(path)
        self.db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS gate_runs(
          id TEXT PRIMARY KEY, task TEXT NOT NULL, policy TEXT NOT NULL,
          limits TEXT NOT NULL, state TEXT NOT NULL, owner TEXT, lease REAL);
        CREATE TABLE IF NOT EXISTS gate_events(
          run TEXT NOT NULL, seq INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(run,seq));
        CREATE TABLE IF NOT EXISTS gate_deliveries(
          task TEXT NOT NULL, policy TEXT NOT NULL, report TEXT NOT NULL,
          run TEXT NOT NULL, output TEXT NOT NULL, PRIMARY KEY(task,policy));
        ''')
    def close(self):self.db.close()
    def events(self,run_id):
        return [parse(r[0]) for r in self.db.execute('SELECT body FROM gate_events WHERE run=? ORDER BY seq',(run_id,))]
    def inspect(self,run_id):
        row=self.db.execute('SELECT state FROM gate_runs WHERE id=?',(run_id,)).fetchone()
        return parse(row[0]) if row else None


async def run(gate,agent,*,store,task_id,limits=None,run_id=None,review_records=None,
              on_event=None,tracer=None,pause_after=None):
    """Resume by run_id; approved review_records are supplied by the host only.

    Uncertain interrupted callbacks are never silently replayed. Consumers use
    the artifact in the returned output; this function never invokes a sender.
    """
    if type(task_id) is not str or not task_id or len(task_id)>256:raise ValueError('task_id须为最多256字符的非空字符串。')
    limits=limits or Limits()
    if not isinstance(limits,Limits):raise ValueError('limits须为Limits。')
    if run_id is not None and (type(run_id) is not str or not run_id or len(run_id)>256):raise ValueError('run_id无效。')
    if review_records is not None and run_id is None:raise ValueError('人工复核须指定现有run_id。')
    if pause_after is not None and (type(pause_after) is not int or pause_after<1):raise ValueError('pause_after须正整数。')
    owned=not isinstance(store,Store);database=Store(store) if owned else store
    db=database.db;owner=uuid4().hex;run_id=run_id or uuid4().hex
    clock=time.monotonic();session_events=0
    agent_spec=dict(type=type(agent).__module__+'.'+type(agent).__qualname__,
                    version=str(getattr(agent,'version','unspecified'))[:128],
                    controlled=getattr(agent,'controlled',False) is True)
    def result(code=None,output=None):
        return dict(run_id=run_id,task_id=task_id,status=state['status'],code=code or state.get('code','RUNNING'),
                    output=output,decision=state.get('decision'),cost=state['cost'],steps=state['steps'],
                    attempts=state['attempts'],elapsed=state['elapsed'],human_reviews=state.get('human_reviews',0),
                    agent_history=state.get('agent_history',[]),trace=database.events(run_id))
    def save():
        state['elapsed']=elapsed()
        changed=db.execute('UPDATE gate_runs SET state=?,lease=? WHERE id=? AND owner=?',
                   (canonical(state),time.time()+max(30,limits.timeout_seconds+5),run_id,owner))
        if changed.rowcount!=1:raise RuntimeError('执行租约已丢失；不能提交状态。')
    def elapsed():return state['_base_elapsed']+time.monotonic()-clock
    def remaining():
        # Human review gets a bounded verification window, without restarting
        # automatic generation or resetting its recorded cost/elapsed totals.
        if state.get('_deadline_exhausted'):return 0
        spent=time.monotonic()-clock if state.get('manual') else elapsed()
        return limits.timeout_seconds-spent
    async def bounded(awaitable,seconds):
        def consume(task):
            if not task.cancelled():
                try:task.exception()
                except Exception:pass
        if seconds<=0:
            if inspect.iscoroutine(awaitable):awaitable.close()
            elif hasattr(awaitable,'cancel'):awaitable.cancel()
            raise asyncio.TimeoutError
        task=asyncio.ensure_future(awaitable)
        try:
            done,_=await asyncio.wait({task},timeout=seconds)
            if task not in done:
                task.cancel();task.add_done_callback(consume)
                raise asyncio.TimeoutError
            return task.result()
        except asyncio.CancelledError:
            task.cancel();task.add_done_callback(consume);raise
    async def emit(name,**payload):
        nonlocal session_events
        seq=db.execute('SELECT COALESCE(MAX(seq),0)+1 FROM gate_events WHERE run=?',(run_id,)).fetchone()[0]
        event=dict(task_id=task_id,run_id=run_id,step_id=f'{run_id}:{seq}',seq=seq,event=name,
                   policy_sha=gate.policy_sha,source_sha=gate.source_sha,elapsed=round(elapsed(),6),
                   agent=agent_spec,
                   attempts=state['attempts'],cost=state['cost'],steps=state['steps'],time=time.time(),**payload)
        db.execute('INSERT INTO gate_events VALUES(?,?,?)',(run_id,seq,canonical(event)))
        save();session_events+=1
        # Observability can fail without authorizing a report or replaying work.
        if on_event is not None and remaining()>0:
            try:
                copied=parse(canonical(event))
                if remaining()<=0:return
                observed=on_event(copied)
                if inspect.isawaitable(observed):
                    budget=remaining();allowance=min(1.,budget)
                    try:await bounded(observed,allowance)
                    except asyncio.TimeoutError:
                        if budget<=1. or remaining()<=0:state['_deadline_exhausted']=True
            except Exception:pass
        if tracer is not None and remaining()>0:
            try:
                with tracer.start_as_current_span('omniagent.'+name) as span:
                    for key in ('task_id','run_id','step_id','policy_sha','source_sha','elapsed','cost'):
                        span.set_attribute('omniagent.'+key,event[key])
            except Exception:pass
    async def review(code):
        state.update(status='REVIEW',code=code,pending=None)
        await emit('review_required',code=code)
        return result()
    try:
        db.execute('BEGIN IMMEDIATE')
        delivered=db.execute('SELECT * FROM gate_deliveries WHERE task=? AND policy=?',(task_id,gate.policy_sha)).fetchone()
        if delivered:
            db.execute('COMMIT')
            try:output=parse(delivered['output'])
            except ValueError:return dict(status='REVIEW',code='STORED_ARTIFACT_INVALID',output=None,run_id=delivered['run'],task_id=task_id)
            decision=gate.check(output)
            if time.monotonic()-clock>=limits.timeout_seconds:
                return dict(status='REVIEW',code='TIMEOUT',output=None,run_id=delivered['run'],task_id=task_id)
            if not decision.allowed or decision.report_sha!=delivered['report']:
                return dict(status='REVIEW',code='STORED_ARTIFACT_INVALID',output=None,run_id=delivered['run'],task_id=task_id)
            previous=database.inspect(delivered['run']) or {}
            return dict(status='DELIVERED',code='ALREADY_DELIVERED',output=decision.output,run_id=delivered['run'],
                        task_id=task_id,decision=decision.to_dict(),trace=database.events(delivered['run']),replayed=True,
                        **{k:previous.get(k,0) for k in ('cost','steps','attempts','elapsed','human_reviews')})
        row=db.execute('SELECT * FROM gate_runs WHERE id=?',(run_id,)).fetchone()
        if row:
            if row['task']!=task_id or row['policy']!=gate.policy_sha or row['limits']!=canonical(asdict(limits)):
                db.execute('ROLLBACK');return dict(status='REVIEW',code='RESUME_CONFIG_MISMATCH',output=None,run_id=run_id)
            if row['owner'] and row['lease']>time.time():
                db.execute('ROLLBACK');return dict(status='BUSY',code='RUN_BUSY',output=None,run_id=run_id)
            state=parse(row['state'])
        else:
            if review_records is not None:
                db.execute('ROLLBACK');return dict(status='REVIEW',code='REVIEW_NOT_PENDING',output=None,run_id=run_id,task_id=task_id)
            state=dict(status='RUNNING',code='RUNNING',phase='generate',candidate=None,evidence=None,
                       decision=None,cost=0,steps=0,attempts=0,elapsed=0,same_errors={},pending=None,human_reviews=0,agent_history=[])
            db.execute('INSERT INTO gate_runs VALUES(?,?,?,?,?,?,?)',
                (run_id,task_id,gate.policy_sha,canonical(asdict(limits)),canonical(state),None,0))
        state['_base_elapsed']=state['elapsed']
        if not state.get('agent_history') or state['agent_history'][-1]!=agent_spec:
            state.setdefault('agent_history',[]).append(agent_spec)
        db.execute('UPDATE gate_runs SET owner=?,lease=? WHERE id=?',
                   (owner,time.time()+max(30,limits.timeout_seconds+5),run_id));db.execute('COMMIT')
        if state['status']=='REVIEW' and review_records is None:return result()
        if review_records is not None:
            if state['status'] not in ('REVIEW','PAUSED'):return dict(status='REVIEW',code='REVIEW_NOT_PENDING',output=None,run_id=run_id)
            try:reviewed=parse(canonical(review_records))
            except (ValueError,TypeError,UnicodeError):return await review('INVALID_REVIEW_INPUT')
            state.update(candidate=reviewed,phase='check',status='RUNNING',pending=None,manual=True,_deadline_exhausted=False)
            state['human_reviews']+=1
            await emit('human_review',record_sha=digest(review_records))
        elif state.get('pending'):
            return await review('INTERRUPTED_STEP_UNCERTAIN')
        else:state['status']='RUNNING'
        await emit('resume' if row else 'start')
        while True:
            if pause_after is not None and session_events>=pause_after:
                state.update(status='PAUSED',code='PAUSED');save();return result()
            if remaining()<=0:return await review('TIMEOUT')
            phase=state['phase']
            if phase in ('generate','retrieve','repair'):
                if state['steps']>=limits.max_steps:return await review('MAX_STEPS')
                if state['cost']+limits.step_cost>limits.max_cost:return await review('MAX_COST')
                function=getattr(agent,phase,None)
                if function is None or not inspect.iscoroutinefunction(function):return await review('ASYNC_AGENT_REQUIRED')
                state['steps']+=1;state['cost']+=limits.step_cost
                state['pending']=phase
                action_id=f'{run_id}:action:{state["steps"]}'
                await emit(phase+'_requested',reservation=limits.step_cost,action_id=action_id)
                if remaining()<=0:
                    state['cost']-=limits.step_cost;state['steps']-=1;state['pending']=None
                    await emit(phase+'_not_started',action_id=action_id,reservation_released=limits.step_cost)
                    return await review('TIMEOUT')
                action_started=time.monotonic()
                context=dict(task_id=task_id,run_id=run_id,idempotency_key=action_id,
                    records=state['candidate'],decision=state['decision'],evidence=state['evidence'],
                    host_evidence=gate.evidence(),remaining_cost=limits.max_cost-state['cost'],
                    remaining_seconds=max(0,remaining()))
                began=False
                async def invoke():
                    nonlocal began
                    copied=parse(canonical(context))
                    if remaining()<=0:raise asyncio.TimeoutError
                    began=True
                    return await function(copied)
                try:
                    step=await bounded(invoke(),remaining())
                    if (not isinstance(step,Step) or type(step.cost) is not int or step.cost<0):raise ValueError('Step无效。')
                    if len(canonical(step.payload).encode('utf-8'))>8*1024*1024:raise ValueError('Step过大。')
                except asyncio.TimeoutError:
                    state['_deadline_exhausted']=True
                    if not began:state['cost']-=limits.step_cost;state['steps']-=1
                    return await review('TIMEOUT')
                except asyncio.CancelledError:
                    # Leave pending checkpoint: resume requires explicit review,
                    # since the callback may already have incurred real work.
                    save();raise
                except Exception:return await review('AGENT_ERROR')
                state['cost']+=max(0,step.cost-limits.step_cost)
                state['pending']=None
                if state['cost']>limits.max_cost:return await review('MAX_COST')
                if remaining()<=0:return await review('TIMEOUT')
                if phase=='retrieve':state.update(evidence=parse(canonical(step.payload)),phase='repair')
                else:state.update(candidate=parse(canonical(step.payload)),phase='check')
                await emit(phase+'_completed',payload_sha=digest(step.payload),reported_cost=step.cost,action_id=action_id,
                           duration_ms=round((time.monotonic()-action_started)*1000,3))
                continue
            if phase=='check':
                if not state.get('manual') and state['attempts']>=limits.max_attempts:return await review('MAX_ATTEMPTS')
                state['attempts']+=1
                decision=gate.check(state['candidate']);state['decision']=decision.to_dict()
                await emit('verify',code=decision.code,report_sha=decision.report_sha,
                           evidence_sha=digest(decision.evidence),issue_codes=[i['code'] for i in decision.issues],duration_ms=decision.elapsed_ms)
                if remaining()<=0:return await review('TIMEOUT')
                if decision.allowed:
                    state['phase']='deliver';save();continue
                if state.get('manual'):return await review('HUMAN_REVIEW_REJECTED')
                if decision.code.startswith('JOIN_') or decision.code in ('GROUP_CONFLICT','SOURCE_VALUE_UNSUPPORTED','VALIDATOR_ERROR'):
                    return await review('UNREPAIRABLE_EVIDENCE')
                fingerprint=digest([{k:i.get(k) for k in ('code','index','metric','reason')} for i in decision.issues])
                count=state['same_errors'].get(fingerprint,0)+1;state['same_errors'][fingerprint]=count
                if count>=limits.same_error_limit:return await review('REPEATED_ERROR')
                if state['attempts']>=limits.max_attempts:return await review('MAX_ATTEMPTS')
                state['phase']='retrieve';save();continue
            if phase=='deliver':
                # Recheck actual current records; no stale tool decision grants a
                # delivery. Insert and state update share one SQLite transaction.
                decision=gate.check(state['candidate'])
                if not decision.allowed:return await review('FINAL_CHECK_FAILED')
                await emit('final_verify',code=decision.code,report_sha=decision.report_sha,duration_ms=decision.elapsed_ms)
                if remaining()<=0:return await review('TIMEOUT')
                db.execute('BEGIN IMMEDIATE')
                existing=db.execute('SELECT report,output,run FROM gate_deliveries WHERE task=? AND policy=?',
                                    (task_id,gate.policy_sha)).fetchone()
                if existing and existing['report']!=decision.report_sha:
                    db.execute('ROLLBACK');return await review('DELIVERY_CONFLICT')
                if existing:
                    try:stored=parse(existing['output']);stored_ok=digest(stored)==existing['report'] and gate.check(stored).allowed
                    except (ValueError,TypeError,UnicodeError):stored_ok=False
                    if not stored_ok:
                        db.execute('ROLLBACK');return await review('STORED_ARTIFACT_INVALID')
                if remaining()<=0:
                    db.execute('ROLLBACK');return await review('TIMEOUT')
                db.execute('INSERT OR IGNORE INTO gate_deliveries VALUES(?,?,?,?,?)',
                    (task_id,gate.policy_sha,decision.report_sha,run_id,canonical(decision.output)))
                state.update(status='DELIVERED',code='ALREADY_DELIVERED' if existing else 'MATCH',decision=decision.to_dict());save()
                seq=db.execute('SELECT COALESCE(MAX(seq),0)+1 FROM gate_events WHERE run=?',(run_id,)).fetchone()[0]
                commit_event=dict(task_id=task_id,run_id=run_id,step_id=f'{run_id}:{seq}',seq=seq,
                    event='delivery_reused' if existing else 'delivery_committed',policy_sha=gate.policy_sha,source_sha=gate.source_sha,
                    elapsed=elapsed(),cost=state['cost'],steps=state['steps'],attempts=state['attempts'],
                    time=time.time(),report_sha=decision.report_sha)
                db.execute('INSERT INTO gate_events VALUES(?,?,?)',(run_id,seq,canonical(commit_event)))
                if remaining()<=0:
                    db.execute('ROLLBACK');return await review('TIMEOUT')
                db.execute('COMMIT')
                await emit('delivery_replay' if existing else 'delivered',report_sha=decision.report_sha)
                return result(output=decision.output)
            return await review('INVALID_CHECKPOINT')
    finally:
        if db.in_transaction:db.execute('ROLLBACK')
        db.execute('UPDATE gate_runs SET owner=NULL,lease=0 WHERE id=? AND owner=?',(run_id,owner))
        if owned:database.close()
