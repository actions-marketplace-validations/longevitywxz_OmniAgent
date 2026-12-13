"""Standalone diagnostics. No network, installs or modification of client settings."""
import argparse
from importlib import util
from importlib.metadata import version, PackageNotFoundError
import json
from pathlib import Path
import sys

from . import __version__, Table, EvidenceVerifier

def optional(module, package, extra):
    try:
        installed=version(package)
        if util.find_spec(module):
            return 'Ready '+installed
    except PackageNotFoundError:
        pass
    return f'Missing optional dependency · python -m pip install "omniagent-evidence[{extra}] @ https://github.com/longevitywxz/OmniAgent/releases/download/v{__version__}/omniagent_evidence-{__version__}-py3-none-any.whl"'

def diagnose():
    v=EvidenceVerifier(Table(b'id,v,x\nA,1,2\nA,2,2\n','t.csv'),keys=['id','v'],value='x',unit=None,expected=[{'id':'A','v':'1'}])
    good=v.verify([dict(id='A',v='1',x='2',ref='R1')])
    bad=v.verify([dict(id='A',v='1',x='2',ref='R2')])
    passed=good['allowed'] and bad['code']=='CITATION_KEY_MISMATCH' and bad['output'] is None
    return {'OmniAgent':__version__, 'Python':sys.version.split()[0], 'Core verifier':'Ready' if passed else 'Failed',
            'MCP':optional('mcp','mcp','mcp'),'REST API':'Ready' if util.find_spec('omniagent.bridge_rest') else 'Missing',
            'Studio':'Ready (source checkout)' if (Path.cwd()/'studio/static/home.html').exists() else 'Requires Studio source checkout',
            'PDF reader':optional('pdfplumber','pdfplumber','studio'),'XLSX':optional('openpyxl','openpyxl','studio'),
            'YAML':optional('yaml','PyYAML','policy'),'LangGraph':optional('langgraph','langgraph','agents'),
            'OpenAI Agents':optional('agents','openai-agents','openai'),
            'Sample verification':'Passed' if passed else 'Failed'}

def mcp_config(client, config, python=None):
    path=Path(config).resolve(strict=True)
    from .bridge import Bridge, loads
    Bridge(loads(path.read_bytes()))
    item={'command':python or sys.executable,'args':['-m','omniagent.bridge_mcp','--config',str(path)]}
    if client=='codex':
        # A source checkout may have no installed wheel. Codex starts stdio
        # outside the project, so explicitly use the package's source root.
        checkout=Path(__file__).resolve().parents[1]
        if (checkout/'pyproject.toml').is_file() and (checkout/'studio/static/home.html').is_file():
            item['cwd']=str(checkout)

        return '[mcp_servers.omniagent]\n'+''.join(k+' = '+json.dumps(v,ensure_ascii=False)+'\n' for k,v in item.items())
    if client=='vscode':
        return json.dumps({'servers':{'omniagent':dict(item,type='stdio')}},indent=2,ensure_ascii=False)
    return json.dumps({'mcpServers':{'omniagent':item}},indent=2,ensure_ascii=False)

def main(argv=None):
    parser=argparse.ArgumentParser(prog='omniagent')
    sub=parser.add_subparsers(dest='mode',required=True)
    d=sub.add_parser('doctor')
    d.add_argument('--json',action='store_true')
    m=sub.add_parser('mcp-config')
    m.add_argument('client',choices=['codex','claude','cursor','vscode'])
    m.add_argument('--config',required=True)
    m.add_argument('--out',help='Create a new config file. Existing files are never overwritten.')
    args=parser.parse_args(argv)
    if args.mode=='doctor':
        data=diagnose()
        print(json.dumps(data,ensure_ascii=False) if args.json else '\n'.join(f'{k:22} {v}' for k,v in data.items()))
        return int(data['Sample verification']!='Passed')
    try:
        content=mcp_config(args.client,args.config)
        if args.out:
            with Path(args.out).open('x',encoding='utf8') as f:
                f.write(content+'\n')
        else:
            print(content)
    except (ValueError,OSError,TypeError,KeyError) as e:
        parser.error(str(e))

if __name__=='__main__':
    raise SystemExit(main())
