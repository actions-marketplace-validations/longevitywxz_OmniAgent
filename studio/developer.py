"""Local-only developer tools. No request can start a command or name a server."""
import asyncio
import csv
import io
import json
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from importlib.metadata import version, PackageNotFoundError

from omniagent.bridge import Bridge, loads, read_tables
from . import devcode
from omniagent.doctor import diagnose, mcp_config
from omniagent.integrations import make_gate

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT/'connectors'/'host-policy.json'


def normalize(config):
    if not isinstance(config,dict):
        raise ValueError('Expected a policy object.')
    config=dict(config)
    data=config['source']
    if isinstance(data,list):
        if not data or not all(isinstance(x,dict) and x and set(x)==set(data[0]) and
                              all(isinstance(v,str) for v in x.values()) for x in data):
            raise ValueError('Use JSON objects with matching fields and string values.')
        fp=io.StringIO(newline='')
        writer=csv.DictWriter(fp,fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
        config['source']={'name':'input.csv','text':fp.getvalue()}
    elif isinstance(data,str):
        config['source']={'name':'input.csv','text':data}
    return config


def replay(data):
    """An isolated simulation. Authority to deliver always remains with the host."""
    started=time.perf_counter()
    timeline=[]
    marker=started

    def event(name,code=None):
        nonlocal marker
        now=time.perf_counter()
        timeline.append(dict(name=name,code=code,elapsed_ms=round(1000*(now-started),3),
                             duration_ms=round(1000*(now-marker),3)))
        marker=now

    options={'failure':'block','conflict':'block'}
    routing=data.get('options',{})
    if not isinstance(routing,dict) or not set(routing)<=set(options) or any(
            v not in ('review','block') for v in routing.values()):
        raise ValueError('Choose block or review for every failed check.')
    options.update(routing)
    event('start')
    config=normalize(data['policy'])
    bridge=Bridge(config)
    event('source')
    task=data['task']
    if type(task) is not str or not task.strip() or len(task)>160:
        raise ValueError('Task ID must be 1–160 characters.')
    run=uuid4().hex
    steps=[]
    def save(name,record,decision):
        steps.append(dict(name=name,task_id=task,run_id=run,step_id=f'{run}:{len(steps)+1}',
                          input=record,code=decision['code'],allowed=decision['allowed'],
                          source_sha=decision['source_sha'],report_sha=decision['report_sha'],
                          elapsed_ms=round((time.perf_counter()-started)*1000,3)))
    for name in ('draft','final'):
        records=data.get(name)
        if name=='draft' and records is None:
            continue
        result=bridge.dispatch('verify_report',{'records':records})
        save(name,records,result)
        event(name,result['code'])
    conflict=any(r['code']=='GROUP_CONFLICT' for r in (result.get('audit') or {}).get('rows',[]))
    route='allow' if result['allowed'] else options['conflict' if conflict else 'failure']
    event(route)
    output={'task':task,'run_id':run,'policy':config,'draft':data.get('draft'),
            'final':records,'steps':steps,'decision':result,'simulation':True,
            'timeline':timeline,'next':route,'options':options}
    if len(json.dumps(output,ensure_ascii=False).encode())>6*1024*1024:
        raise ValueError('Replay exceeds 6 MiB. Use a smaller example.')
    if data.get('recipes') is True:
        output['templates']=devcode.templates()
        output['encoded']=devcode.payload(output)
    return output


async def mcp_smoke():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params=StdioServerParameters(command=sys.executable,args=['-B','-m','omniagent.bridge_mcp','--config',str(POLICY)])
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            names=[tool.name for tool in (await session.list_tools()).tools]
            results=[]
            for ref in ('R1','R2'):
                row=dict(model='Model A',version='v1',accuracy='91',ref=ref)
                r=await session.call_tool('verify_report',{'request':{'records':[row]}})
                if r.isError:
                    raise ValueError('MCP call rejected.')
                results.append((r.structuredContent or loads(r.content[0].text))['code'])
            return dict(tools=names,decisions=results)


def health():
    """Local evidence only, no environment variables or remote probes."""
    from omniagent import __version__
    info=diagnose()
    checks={'Python SDK':dict(status='verified' if info.get('Sample verification')=='Passed' else 'failed',
                              version=__version__)}
    for title,package in [('MCP Server','mcp'),('LangChain','langchain'),('LangGraph','langgraph'),
                          ('Deep Agents','deepagents'),('OpenAI Agents SDK','openai-agents')]:
        try:
            checks[title]=dict(status='installed',version=version(package))
        except PackageNotFoundError:
            checks[title]=dict(status='missing')
    checks['Dify']=dict(status='disconnected')
    checks['Model provider']=dict(status='disconnected')
    checks['GitHub Actions']=dict(status='workflow' if (ROOT/'.github/workflows/evidence.yml').is_file() else 'unchecked')
    return checks


def demo(kind):
    if kind=='health':
        return health()
    if kind=='doctor':
        return diagnose()
    if kind=='mcp':
        async def check():
            return await asyncio.wait_for(mcp_smoke(),30)
        return asyncio.run(check())
    if kind=='config':
        return {c:mcp_config(c,POLICY) for c in ('codex','claude','cursor','vscode')}
    if kind=='openai':
        if __package__=='omniagent.studio':
            from ..examples.agent_gate.openai_demo import smoke
        else:
            from examples.agent_gate.openai_demo import smoke
        return asyncio.run(smoke())
    if kind=='langgraph':
        v=Bridge(loads(POLICY.read_bytes())).verifier
        with tempfile.TemporaryDirectory() as d:
            graph=make_gate(v,str(Path(d)/'demo.db'),'sample')
            return [graph.invoke({'text':json.dumps([dict(model='Model A',version='v1',accuracy='91',ref=ref)])})
                    for ref in ('R2','R1','R1')]
    if kind=='flow':
        from omniagent.flow import run
        if __package__=='omniagent.studio':
            from ..examples.agent_gate.flow_demo import ControlledAgent,gate
        else:
            from examples.agent_gate.flow_demo import ControlledAgent,gate
        events=[]
        with tempfile.TemporaryDirectory() as d:
            result=asyncio.run(run(gate(),ControlledAgent(),store=str(Path(d)/'review.db'),
                                   task_id='controlled',on_event=events.append))
        return {'controlled':True,'events':events,'result':result}
    raise ValueError('Unknown integration.')


def handle(raw):
    data=loads(raw)
    if data['operation']=='fields':
        src=normalize({'source':data['source']})['source']
        info=read_tables(src['text'].encode(),src['name'])[0]['table'].info()
        return {'columns':info['columns'],'rows':info['rows']}
    if data['operation']=='replay':
        return replay(data)
    try:
        return demo(data['operation'])
    except ModuleNotFoundError as exc:
        raise ValueError(f'Missing {exc.name}. Run omniagent doctor to check optional packages.') from exc
