"""Build an offline, per-user x64 installer from the actual release wheel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from urllib.request import urlopen
import zipfile

HERE = Path(__file__).resolve().parent
VERSION = tomllib.loads((HERE.parents[1] / 'pyproject.toml').read_text('utf8'))['project']['version']
RUNTIME = 'python-3.12.10-embed-amd64.zip'
RUNTIME_SHA = '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3'
URL = 'https://www.python.org/ftp/python/3.12.10/' + RUNTIME
COMPILER = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(out, offline):
    folder = out / 'wheels'
    folder.mkdir(exist_ok=True)
    archive = out / RUNTIME
    if not archive.exists() and not offline:
        with urlopen(URL, timeout=120) as response:
            payload = response.read()
        if hashlib.sha256(payload).hexdigest() != RUNTIME_SHA:
            raise ValueError('Unexpected CPython runtime archive')
        archive.write_bytes(payload)
    if digest(archive) != RUNTIME_SHA:
        raise ValueError('Incorrect CPython runtime archive')
    lock = HERE / 'requirements-win64.txt'
    hashes = [line.split('--hash=sha256:')[1] for line in lock.read_text('utf8').splitlines() if line]
    local = {digest(f):f for f in folder.glob('*.whl')}
    if not set(hashes).issubset(local) and not offline:
        subprocess.run([sys.executable, '-m', 'pip', 'download', '--require-hashes',
                        '--index-url', 'https://pypi.org/simple/', '--only-binary=:all:',
                        '--no-deps', '-d', str(folder), '-r', str(lock)], check=True)
        local = {digest(f):f for f in folder.glob('*.whl')}
    return archive, [local[h] for h in hashes]


def pack(temp, runtime, wheels):
    app = temp / 'app'
    libs = app / 'runtime' / 'Lib' / 'site-packages'
    libs.mkdir(parents=True)
    with zipfile.ZipFile(runtime) as z:
        z.extractall(app/'runtime')
    (app/'runtime/python312._pth').write_bytes(b'python312.zip\r\n.\r\nLib\\site-packages\r\n')
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if '.data/scripts/' in name or name.endswith('/'):
                    continue
                if '.data/' in name or Path(name).is_absolute() or '..' in Path(name).parts:
                    raise ValueError(f'Unsupported wheel member {name}')
                if (libs / name).exists():
                    raise ValueError(f'Duplicate wheel member {name}')
                z.extract(name, libs)
    (app/'launch.py').write_bytes((HERE/'launch.py').read_bytes())
    (app/'Uninstall.ps1').write_bytes((HERE/'Uninstall.ps1').read_bytes())
    (app/'OmniAgent.cmd').write_bytes(
        b'@echo off\r\nsetlocal\r\nchcp 65001 >nul\r\n'
        b'"%~dp0runtime\\python.exe" -X utf8 -B "%~dp0launch.py" %*\r\n'
        b'if errorlevel 1 (pause & exit /b 1)\r\n')
    (app/'Uninstall.cmd').write_bytes(
        b'@echo off\r\ncd /d "%TEMP%"\r\n'
        b'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Uninstall.ps1"\r\n')
    py = str(app/'runtime/python.exe')
    for args in (['-m','omniagent.doctor','demo'],
                 ['-c', 'import pdfplumber, pypdfium2, PIL, xlrd, docx, openpyxl, omniagent.studio.__main__, omniagent; '
                        f'assert omniagent.__version__ == {VERSION!r}']):
        subprocess.run([py, '-X','utf8','-B',*args], check=True, cwd=temp)
    files = [{'path':p.relative_to(app).as_posix(),'sha256':digest(p)}
             for p in sorted(app.rglob('*')) if p.is_file()]
    index = dict(name='OmniAgent',version=VERSION,files=files)
    (app/'OmniAgent-contents.json').write_text(json.dumps(index),encoding='utf8')
    with zipfile.ZipFile(temp / 'payload.zip','w',zipfile.ZIP_DEFLATED) as z:
        for path in app.rglob('*'):
            if path.is_file():
                z.write(path, path.relative_to(app))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--wheel',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--offline',action='store_true')
    args = cli.parse_args()
    if not COMPILER.is_file() or sys.version_info[:2] != (3, 12):
        cli.error('Run on x64 Windows with .NET Framework 4.8 and Python 3.12')
    if args.wheel.name != f'omniagent_evidence-{VERSION}-py3-none-any.whl':
        cli.error('Wheel name must match pyproject.toml')
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    runtime, deps = prepare(out, args.offline)
    exe = out / f'OmniAgent-Setup-{VERSION}.exe'
    with tempfile.TemporaryDirectory(dir=out) as name:
        temp = Path(name)
        pack(temp, runtime, deps+[args.wheel.resolve()])
        source = (HERE/'Setup.cs').read_text('utf8').replace('BUILD_VERSION',VERSION)
        (temp/'Setup.cs').write_text(source,encoding='utf-8-sig')
        subprocess.run([str(COMPILER),'/nologo','/target:winexe','/platform:x64',
                        '/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll',
                        '/r:System.Windows.Forms.dll','/r:Microsoft.CSharp.dll',
                        '/resource:payload.zip,OmniAgent.zip','/out:setup.exe','Setup.cs'],
                       cwd=temp, check=True)
        (temp/'setup.exe').replace(exe)
    print('wheel',digest(args.wheel))
    print('installer',digest(exe),exe)


if __name__=='__main__':
    main()
