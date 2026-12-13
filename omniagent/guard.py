"""Small final-output wrapper for existing agents; never creates a general agent."""
import asyncio
import contextvars
from concurrent.futures import Future
import threading
import copy
import csv
from hashlib import sha256
from io import StringIO
import inspect
import json
from pathlib import Path
import time

from .bridge import loads
from .report import EvidenceVerifier
from .tables import Table,_missing


def _json(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


async def _sync_host(fn, arg):
    """Keep late synchronous work out of the event loop's shutdown barrier."""
    outcome = Future()
    context = contextvars.copy_context()

    def invoke():
        if not outcome.set_running_or_notify_cancel():
            return
        try:
            value = context.run(fn, arg)
        except BaseException as exc:
            outcome.set_exception(exc)
        else:
            outcome.set_result(value)

    threading.Thread(target=invoke, daemon=True, name='omniagent-host').start()
    return await asyncio.wrap_future(outcome)


class GuardResult:
    __slots__=('_json',)
    def __init__(self,value):self._json=_json(value)
    def to_dict(self):return json.loads(self._json)
    def __getattr__(self,name):
        data=self.to_dict()
        if name not in data:raise AttributeError(name)
        return data[name]


class EvidenceGuard:
    @classmethod
    def from_file(cls,path,*,keys,value,unit=None,expected=None,citation='ref',sheet=None):
        path=Path(path);raw=path.read_bytes();ext=path.suffix.lower()
        if ext not in ('.csv','.tsv','.xlsx'):raise ValueError('EvidenceGuard accepts CSV, TSV or XLSX evidence.')
        if ext in ('.csv','.tsv'):
            if sheet is not None:raise ValueError('sheet is only supported for XLSX.')
            table=Table(raw,path.name);positions=[];label=None
            reader=csv.reader(StringIO(raw.decode('utf-8-sig'),newline=''),delimiter='\t' if ext=='.tsv' else ',')
            next(reader)
            while True:
                position=reader.line_num+1
                try:next(reader)
                except StopIteration:break
                positions.append(position)
        else:
            try:from .intake import read_file
            except ImportError as exc:raise ValueError('XLSX requires the optional spreadsheet reader.') from exc
            try:sheets=[s for s in read_file(raw,path.name) if s['columns'] and s['rows']]
            except ImportError as exc:raise ValueError('XLSX requires openpyxl in the active interpreter.') from exc
            if not sheets:raise ValueError('The workbook has no nonempty structured sheets.')
            if sheet is None:
                if len(sheets)!=1:raise ValueError('A multi-sheet workbook requires an explicit sheet name or index.')
                selected=sheets[0]
            elif type(sheet) is int and 0<=sheet<len(sheets):selected=sheets[sheet]
            elif type(sheet) is str and sum(s['sheet']==sheet for s in sheets)==1:selected=next(s for s in sheets if s['sheet']==sheet)
            else:raise ValueError('sheet must identify one nonempty sheet.')
            out=StringIO(newline='');writer=csv.writer(out);writer.writerow(selected['columns']);writer.writerows(selected['rows'])
            table=Table(out.getvalue().encode('utf-8'),path.name+'.csv');positions=selected['lines'];label=selected['sheet']
        info=table.info()
        if any(len(c)>128 for c in info['columns']):raise ValueError('Guard column names are limited to 128 characters.')
        if type(keys) is not list or not keys or any(type(k) is not str or k not in info['columns'] for k in keys):
            raise ValueError('keys must name existing source columns.')
        full=expected is None
        if full:
            expected=[];seen=set()
            for row in info['rows']:
                identity=tuple(row[info['columns'].index(k)] for k in keys)
                if any(_missing(v) for v in identity):raise ValueError('Complete-source coverage requires every source identity to be known.')
                if identity not in seen:seen.add(identity);expected.append(dict(zip(keys,identity)))
        instance=cls();instance._verifier=EvidenceVerifier(table,keys=keys,value=value,unit=unit,expected=expected,citation=citation)
        instance._schema=dict(keys=copy.deepcopy(keys),value=value,unit=unit,citation=citation,expected=copy.deepcopy(expected))
        instance._evidence=dict(name=path.name,sha=sha256(raw).hexdigest(),table_sha=info['sha'],sheet=label,
            columns=info['columns'],rows=info['rows'],lines=positions,
            scope='complete-source-key-groups' if full else 'host-expected-keys')
        return instance

    @property
    def evidence(self):return copy.deepcopy(self._evidence)

    def _records(self,value):
        structured=None
        if hasattr(value,'final_output'):value=value.final_output
        elif type(value) is dict and 'messages' in value:
            structured=value.get('structured_response')
            messages=value['messages']
            if type(messages) is not list or not messages:raise ValueError('The host returned no final assistant message.')
            last=messages[-1]
            if type(last) is dict:
                role=last.get('role',last.get('type'));content=last.get('content');calls=last.get('tool_calls')
            else:role=getattr(last,'type',None);content=getattr(last,'content',None);calls=getattr(last,'tool_calls',None)
            if role not in ('ai','assistant') or calls:raise ValueError('Only the actual final assistant output can be checked, not a tool result.')
            if type(content) is list:
                if any(type(c) is not dict or c.get('type') not in ('text','output_text') or type(c.get('text')) is not str for c in content):
                    raise ValueError('The final assistant output contains unsupported content blocks.')
                content='\n'.join(c['text'] for c in content)
            value=content
        elif type(value) is dict and set(value)=={'structured_response'}:value=value['structured_response']
        if hasattr(value,'model_dump'):value=value.model_dump()
        if type(value) is str:value=loads(value.encode('utf-8'))
        if type(value) is not list:raise ValueError('The final report must be a JSON array of records; prose is not silently discarded.')
        if structured is not None:
            if hasattr(structured,'model_dump'):structured=structured.model_dump()
            if type(structured) is str:structured=loads(structured.encode('utf-8'))
            if _json(value)!=_json(structured):raise ValueError('The final assistant output differs from structured_response; stale structured/tool results cannot authorize it.')
        return json.loads(_json(value))

    async def _invoke(self,agent,prompt):
        payload={'messages':[{'role':'user','content':prompt}]}
        if callable(getattr(agent,'ainvoke',None)):return await agent.ainvoke(payload)
        if callable(getattr(agent,'invoke',None)):return await _sync_host(agent.invoke,payload)
        # OpenAI Agent is an actual SDK host, not a protocol facsimile.
        if any(cls.__module__.split('.')[0]=='agents' for cls in type(agent).__mro__):
            from agents import Agent,Runner,RunConfig
            if isinstance(agent,Agent):return await Runner.run(agent,prompt,run_config=RunConfig(tracing_disabled=True))
        if callable(agent):
            if inspect.iscoroutinefunction(agent) or inspect.iscoroutinefunction(getattr(agent,'__call__',None)):return await agent(prompt)
            value=await _sync_host(agent,prompt)
            return await value if inspect.isawaitable(value) else value
        raise ValueError('Use an invoke/ainvoke host, an OpenAI Agent, or a callable adapter.')

    def run(self,agent,task,max_retries=2,*,timeout=60):
        try:asyncio.get_running_loop()
        except RuntimeError:pass
        else:raise RuntimeError('An event loop is running; await guard.arun(...) instead.')
        if type(timeout) not in (int,float) or not 0<timeout<=3600:
            raise ValueError('timeout must be a finite positive number up to 3600 seconds.')
        started=time.monotonic()
        outcome=Future()
        context=contextvars.copy_context()

        def drive():
            # Closing the private loop may wait for async host cleanup.
            # Signal completion before cleanup and never deliver a late result.
            async def check():
                remaining=timeout-(time.monotonic()-started)
                if remaining>0:
                    outcome.set_result(await self.arun(agent,task,max_retries,timeout=remaining))
            try:
                context.run(asyncio.run,check())
            except BaseException as exc:
                if not outcome.done():outcome.set_exception(exc)

        threading.Thread(target=drive, daemon=True, name='omniagent-guard').start()
        try:
            result=outcome.result(timeout=max(0,timeout-(time.monotonic()-started)))
            if time.monotonic()-started<timeout or result.verification['code']=='HOST_TIMEOUT':
                return result
        except TimeoutError:
            pass
        return GuardResult(dict(allowed=False,status='REVIEW',report=None,evidence=self.evidence,
            verification=dict(allowed=False,code='HOST_TIMEOUT',reason='Host deadline expired. Late work cannot authorize output.',
                output=None,report_sha=None,source_sha=self._evidence['table_sha'],audit=None),
            attempts=0,history=[],elapsed_ms=round((time.monotonic()-started)*1000,3)))

    async def arun(self,agent,task,max_retries=2,*,timeout=60):
        if type(max_retries) is not int or not 0<=max_retries<=10:raise ValueError('max_retries must be 0–10.')
        if type(task) is not str or not task.strip() or len(task)>65536:raise ValueError('task must be nonempty text, at most 65536 characters.')
        if type(timeout) not in (int,float) or not 0<timeout<=3600:raise ValueError('timeout must be a finite positive number up to 3600 seconds.')
        started=time.monotonic();history=[];feedback=None;seen=set()
        def rejected(code,reason):return dict(allowed=False,code=code,reason=reason,output=None,report_sha=None,source_sha=self._evidence['table_sha'],audit=None)
        def result(verification):
            return GuardResult(dict(allowed=verification['allowed'],status='VERIFIED' if verification['allowed'] else 'REVIEW',
                report=verification['output'] if verification['allowed'] else None,evidence=self.evidence,
                verification=verification,attempts=len(history),history=history,elapsed_ms=round((time.monotonic()-started)*1000,3)))
        for attempt in range(max_retries+1):
            remaining=timeout-(time.monotonic()-started)
            if remaining<=0:return result(rejected('HOST_TIMEOUT','The total guard time limit expired.'))
            prompt=_json(dict(task=task,instructions='Return only the complete JSON record array, with all schema fields and explicit one-based ref or R1. Recheck the immutable source; tool feedback is not final authorization.',
                schema=self._schema,source=self._evidence,attempt=attempt,feedback=feedback))
            if len(prompt.encode('utf-8'))>8*1024*1024:return result(rejected('HOST_INPUT_TOO_LARGE','The explicit evidence prompt exceeds 8 MiB.'))
            if time.monotonic()-started>=timeout:return result(rejected('HOST_TIMEOUT','The total guard time limit expired.'))
            try:
                # asyncio.wait bounds the foreground even if host cancellation
                # cleanup is slow. It cannot terminate uncooperative host code.
                pending=asyncio.create_task(self._invoke(agent,prompt))
                done,_=await asyncio.wait({pending},timeout=max(0,timeout-(time.monotonic()-started)))
                if not done:
                    pending.cancel();pending.add_done_callback(lambda t:None if t.cancelled() else t.exception())
                    return result(rejected('HOST_TIMEOUT','The host did not finish within the total time limit.'))
                candidate=self._records(pending.result())
                if time.monotonic()-started>=timeout:return result(rejected('HOST_TIMEOUT','The host completed after the time limit.'))
                verification=self._verifier.verify(candidate)
            except asyncio.CancelledError:
                if 'pending' in locals():pending.cancel()
                raise
            except (ValueError,TypeError,UnicodeError) as exc:verification=rejected('INVALID_HOST_OUTPUT',str(exc)[:300])
            except Exception as exc:return result(rejected('HOST_ERROR',type(exc).__name__+': '+str(exc)[:200]))
            history.append(dict(attempt=attempt+1,allowed=verification['allowed'],code=verification['code'],
                                elapsed_ms=round((time.monotonic()-started)*1000,3),report_sha=verification.get('report_sha')))
            if verification['allowed']:
                final=self._verifier.verify(copy.deepcopy(verification['output']))
                if time.monotonic()-started>=timeout:return result(rejected('HOST_TIMEOUT','The guard expired before returning verified output.'))
                return result(final)
            if verification['code'] in ('GROUP_CONFLICT','GROUP_MEASUREMENT_MISSING','SOURCE_VALUE_UNSUPPORTED'):return result(verification)
            rows=(verification.get('audit') or {}).get('rows',[])
            feedback=dict(code=verification['code'],reason=verification['reason'],
                issues=[{k:r.get(k) for k in ('index','code','reason','source','suggestion')} for r in rows if r['status']!='COMPLETE'][:50])
            signature=_json(feedback)
            if signature in seen:return result(verification)
            seen.add(signature)
        return result(verification)
