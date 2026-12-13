"""OmniAgent CLI. Doctor and demo work offline."""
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
    return f'Missing optional dependency · python -m pip install "omniagent-evidence[{extra}]"'


def _studio_module():
    # Keep the installed code and data under the omniagent namespace. In a
    # checkout import this project's sibling package, never a random studio.
    if (Path(__file__).resolve().parent/'studio'/'__main__.py').is_file():
        return 'omniagent.studio'
    if (Path(__file__).resolve().parents[1]/'studio'/'__main__.py').is_file():
        return 'studio'
    return None


def _studio_missing():
    return [m for m in ('pdfplumber','pypdfium2','PIL','openpyxl','xlrd','docx')
            if util.find_spec(m) is None]


def _studio_status():
    if not _studio_module():
        return 'Studio files unavailable. Reinstall omniagent-evidence[studio].'
    if _studio_missing():
        return 'Missing optional dependencies · python -m pip install "omniagent-evidence[studio]"'
    return 'Ready · omniagent studio'

def diagnose():
    v=EvidenceVerifier(Table(b'id,v,x\nA,1,2\nA,2,2\n','t.csv'),keys=['id','v'],value='x',unit=None,expected=[{'id':'A','v':'1'}])
    good=v.verify([dict(id='A',v='1',x='2',ref='R1')])
    bad=v.verify([dict(id='A',v='1',x='2',ref='R2')])
    passed=good['allowed'] and bad['code']=='CITATION_KEY_MISMATCH' and bad['output'] is None
    return {'OmniAgent':__version__, 'Python':sys.version.split()[0], 'Core verifier':'Ready' if passed else 'Failed',
            'MCP':optional('mcp','mcp','mcp'),'REST API':'Ready' if util.find_spec('omniagent.bridge_rest') else 'Missing',
            'Studio':_studio_status(),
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

def demo():
    print('Loading sample evidence...')
    verifier=EvidenceVerifier(Table(b'model,version,accuracy\nA,v1,91\nA,v2,91\n','example.csv'),
                              keys=['model','version'],value='accuracy',unit=None,
                              expected=[dict(model='A',version='v1')])
    def verify(ref):
        return verifier.verify([dict(model='A',version='v1',accuracy='91',ref=ref)])
    draft=verify('R1')
    final=verify('R2')
    if not draft['allowed'] or final['allowed'] or final['output'] is not None or final['code']!='CITATION_KEY_MISMATCH':
        print('Unexpected verification result.',file=sys.stderr)
        return 1
    suggestion=final['audit']['rows'][0]['suggestion']
    if suggestion!=0 or not verify('R'+str(suggestion+1))['allowed']:
        print('Correction could not be verified.',file=sys.stderr)
        return 1
    print('Draft verification    PASSED\nFinal verification    BLOCKED', final['code'])
    print('Expected version      v1\nCited version         v2')
    print('Suggested correction  R2 -> R1\nRecheck               PASSED')
    print('Run omniagent studio to inspect the example. '+_studio_status())
    return 0


def studio(argv):
    from importlib import import_module
    from http.server import ThreadingHTTPServer
    from threading import Timer
    import webbrowser
    parser=argparse.ArgumentParser(prog='omniagent studio',description='Open the local OmniAgent workspace.')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--data',type=Path,help='Folder containing optional PDF examples')
    parser.add_argument('--no-browser',action='store_true',help='Serve without opening a browser')
    parser.add_argument('--container',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    if not 0<=args.port<=65535:
        parser.error('Expected a port from 0 to 65535')
    module=_studio_module()
    if not module or _studio_missing():
        parser.error(_studio_status())
    app=import_module(module+'.__main__')
    # Docker must publish the identical port on the host loopback interface.
    if args.container and not Path('/.dockerenv').is_file():
        parser.error('--container is reserved for the Docker image')
    listen='0.0.0.0' if args.container else '127.0.0.1'
    try:
        server=ThreadingHTTPServer((listen,args.port),app.Handler)
    except OSError as exc:
        parser.error(f'Unable to bind port {args.port}. Try --port 8766. {exc}')
    with server:
        server.data=(args.data or (app.ROOT/'demo-data')).resolve()
        url=f'http://127.0.0.1:{server.server_port}/'
        print(f'OmniAgent Studio {url}  (Ctrl+C to stop)',flush=True)
        if not args.no_browser and not args.container:
            Timer(.4,webbrowser.open,args=[url]).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    command=argv[0] if argv else ''
    if command=='studio':
        return studio(argv[1:])
    if command=='check':
        from .bridge_cli import main as check
        return check(argv)
    if command=='serve':
        from .bridge_rest import main as serve
        return serve(argv[1:])
    if command=='mcp':
        from .bridge_mcp import main as mcp
        return mcp(argv[1:])
    parser=argparse.ArgumentParser(prog='omniagent')
    parser.add_argument('--version',action='version',version=__version__)
    sub=parser.add_subparsers(dest='mode',required=True)
    sub.add_parser('demo',help='Run an offline final-report check')
    sub.add_parser('studio',help='Launch the local workspace')
    sub.add_parser('check',help='Compare claims against source data')
    sub.add_parser('serve',help='Run the local REST API')
    sub.add_parser('mcp',help='Run the stdio MCP server')
    d=sub.add_parser('doctor',help='Check dependencies and verify a sample')
    d.add_argument('--json',action='store_true')
    m=sub.add_parser('mcp-config')
    m.add_argument('client',choices=['codex','claude','cursor','vscode'])
    m.add_argument('--config',required=True)
    m.add_argument('--out',help='Create a new config file. Existing files are never overwritten.')
    args=parser.parse_args(argv)
    if args.mode=='demo':
        return demo()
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
