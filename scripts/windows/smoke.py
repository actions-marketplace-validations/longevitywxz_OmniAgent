"""Exercise the silent install path in a fresh directory. No Start menu changes."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import socket
import subprocess
import time
from urllib.error import URLError, HTTPError
from urllib.request import build_opener, ProxyHandler, Request
import uuid
import zipfile


def check_http(port):
    from openpyxl import Workbook
    from docx import Document
    http = build_opener(ProxyHandler({}))
    base = f'http://127.0.0.1:{port}'

    def call(path, data=None, name='input.csv'):
        req = Request(base+path, data, {'X-Workspace':'local','X-Pdf-Name':name})
        try:
            with http.open(req, timeout=10) as response:
                return response.read()
        except HTTPError as exc:
            raise RuntimeError(f'{path} returned {exc.code} {exc.read()!r}') from exc

    for _ in range(50):
        try:
            info = json.loads(call('/api/ready'))
            assert info['app']=='OmniAgent Studio' and info['ok']
            print('ready', info['version'])
            break
        except URLError:
            time.sleep(.2)
    else:
        raise TimeoutError('Studio failed to start')
    for path in ['/', '/desk.js', '/desk.css', '/desk-tools.js', '/console', '/console.js',
                 '/api/catalog', '/paper', '/batch', '/workspace']:
        assert call(path), path
    x = BytesIO()
    wb = Workbook()
    wb.active.append(['region','amount'])
    wb.active.append(['East',123])
    wb.save(x)
    assert json.loads(call('/api/intake', x.getvalue(), 'test.xlsx'))[0]['rows'][0] == ['East','123']
    doc = Document()
    doc.add_paragraph('Revenue 123 [R1]')
    f = BytesIO()
    doc.save(f)
    assert 'Revenue 123' in json.loads(call('/api/intake', f.getvalue(), 'test.docx'))[0]['text']
    assert json.loads(call('/api/developer', b'{"operation":"config"}'))['codex']
    result = json.loads(call('/api/developer', b'{"operation":"flow"}'))
    assert result['result']['status']=='DELIVERED'
    print('static pages + xlsx + docx + bundled host config + correction flow OK')
    sample = '地区,季度,销售额\n华东,一季度,120\n华东,二季度,120\n华南,一季度,80\n'
    source = json.loads(call('/api/intake', sample.encode('utf8'), 'sales.csv'))[0]
    request = dict(source=source, text='华东一季度销售额为120万元 [R2]。')
    row = json.loads(call('/api/desk', json.dumps(request).encode()))['entries'][0]
    assert row['code']=='CITATION_KEY_MISMATCH'
    request['edits']={'0':dict(original=row['original'],accept=True)}
    updated=json.loads(call('/api/desk', json.dumps(request).encode()))
    final = updated['entries'][0]
    assert final['ref']=='R1' and final['code']=='CITATION_KEY_MISMATCH'
    assert final['status']==final['recheck']=='SEMANTIC_REVIEW'
    request['action']='bundle'
    with zipfile.ZipFile(BytesIO(call('/api/desk', json.dumps(request).encode()))) as z:
        assert sum(n.endswith('.docx') for n in z.namelist())>=2
        assert any(n.endswith('.xlsx') for n in z.namelist())
    print('reference correction + semantic hold + report export OK')


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('setup',type=Path)
    args = parser.parse_args()
    exe = args.setup.resolve(strict=True)
    folder = exe.parent / ('离线 安装 & test-' + uuid.uuid4().hex[:8])
    flags = {'creationflags':subprocess.CREATE_NO_WINDOW, 'cwd':exe.parent}
    subprocess.run([str(exe),'--portable',str(folder)], check=True,timeout=90,**flags)
    print('installed',folder)
    # Existing directories must not be overwritten.
    assert subprocess.run([str(exe),'--portable',str(folder)], timeout=15,**flags).returncode == 1
    port = free_port()
    python = folder/'runtime/python.exe'
    options = ['--no-browser','--port',str(port)]
    env = dict(os.environ, PATH=os.environ['SystemRoot']+'\\System32', PYTHONPATH='', PYTHONHOME='')
    server = subprocess.Popen([str(python),'-X','utf8','-B',str(folder/'launch.py'),*options],
                              env=env,**flags)
    try:
        check_http(port)
        reuse = subprocess.run([str(folder/'OmniAgent.cmd'),*options],stdout=subprocess.PIPE,
                               env=env,timeout=20,check=True,**flags)
        assert b'Reusing OmniAgent Studio' in reuse.stdout
        print('launcher reuse OK')
    finally:
        server.terminate()
        server.wait(timeout=10)
    keep = folder/'user file.txt'
    keep.write_text('keep',encoding='utf8')
    uninstall = subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',
                                str(folder/'Uninstall.ps1'),'-Quiet'],timeout=90,
                               stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**flags)
    if uninstall.returncode:
        raise RuntimeError(uninstall.stdout.decode('gb18030', errors='replace'))
    assert list(folder.iterdir())==[keep] and keep.read_text('utf8')=='keep'
    print('uninstall preserved user file OK')


if __name__=='__main__':
    main()
