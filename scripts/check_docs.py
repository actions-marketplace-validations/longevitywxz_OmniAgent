"""Run trusted repository examples from scratch and check release labels and links."""
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote
import sys
import tomllib

ROOT=Path(__file__).resolve().parents[1]
project=tomllib.loads((ROOT/'pyproject.toml').read_text('utf8'))['project']
version=project['version']
package=project['name']
for page in ('README.md', 'README.zh-CN.md', 'docs/guide.html'):
    text=(ROOT/page).read_text('utf8')
    if f'https://pypi.org/project/{package}/' not in text or f'python -m pip install {package}\nomniagent doctor' not in text:
        raise ValueError(f'Missing PyPI quick start for {package} in {page}')
for name in ('README.md','README.zh-CN.md','docs/report-sdk.md','docs/cookbook.md'):
    content=(ROOT/name).read_text('utf8')
    blocks=re.findall(r'^```python\s*\n(.*?)^```',content,re.M|re.S)
    if name in ('README.md','docs/report-sdk.md') and not blocks:
        raise ValueError(f'No runnable examples in {name}')
    for n,block in enumerate(blocks,1):
        print(name,n,flush=True)
        subprocess.run([sys.executable,'-X','utf8','-B','-c',block],cwd=ROOT,check=True,timeout=45)
    for cmd in re.findall(r'python -m (?:pip|omniagent)[^\n`]+',content):
        if cmd.startswith('python -m pip install omniagent') and cmd != f'python -m pip install {package}':
            raise ValueError(f'Unexpected package install command in {name}')
for f in [ROOT/'README.md',ROOT/'README.zh-CN.md',ROOT/'CONTRIBUTING.md',ROOT/'examples/README.md',*(ROOT/'docs').glob('*.md')]:
    content=re.sub(r'```.*?```','',f.read_text('utf8'),flags=re.S)
    for link in re.findall(r'\]\(([^)]+)\)',content):
        if link.startswith(('https:','http:','mailto:','#')):continue
        path=(f.parent/unquote(link.split('#')[0])).resolve()
        if not path.is_relative_to(ROOT) or not path.exists():
            raise ValueError(f'{f.name} missing {link}')
for fn in ('studio/static/shell.js','studio/static/home.html','studio/static/notebook.js','scripts/start_studio.ps1','omniagent/__init__.py'):
    if version not in (ROOT/fn).read_text('utf8'):
        raise ValueError(f'Version {version} missing in {fn}')
for fn in ('report-sdk.md','workflows.md','演示指南.md','studio-guide.md'):
    t=(ROOT/'docs'/fn).read_text('utf8')
    if re.search(r'0\.[45]\.0|assert __version__ ==',t):
        raise ValueError('Stale guide '+fn)
print('OK',version)
