"""Start a private loopback server or reuse an existing copy of this installation."""
import argparse
import contextlib
import http.client
import hashlib
import json
import socket
import sys
import webbrowser

from omniagent import __version__
from omniagent.doctor import main
from omniagent.studio.review import ROOT

parser = argparse.ArgumentParser()
parser.add_argument('--port', type=int, default=8765)
parser.add_argument('--no-browser', action='store_true')
args = parser.parse_args()
if not 1024 <= args.port <= 65515:
    parser.error('Expected a port in 1024..65515')
instance = hashlib.sha256(str(ROOT.resolve()).encode()).hexdigest()[:16]
first_free = None
for port in range(args.port, args.port + 21):
    url = f'http://127.0.0.1:{port}/'
    try:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', port))
        if first_free is None:
            first_free = port
        continue
    except OSError:
        pass
    try:
        with contextlib.closing(http.client.HTTPConnection('127.0.0.1', port, timeout=.5)) as conn:
            conn.request('GET', '/api/ready')
            reply = conn.getresponse()
            if reply.status != 200:
                continue
            info = json.loads(reply.read(4096))
        if (isinstance(info, dict) and info.get('ok') is True and info.get('app') == 'OmniAgent Studio'
                and info.get('instance') == instance and info.get('version') == __version__):
            print('Reusing OmniAgent Studio', url, flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            sys.exit(0)
    except (ValueError, OSError, http.client.HTTPException):
        continue

if first_free is None:
    parser.error('The next 21 ports are busy. Try another --port.')
sys.exit(main(['studio', '--port', str(first_free)] + (['--no-browser'] if args.no_browser else [])))
