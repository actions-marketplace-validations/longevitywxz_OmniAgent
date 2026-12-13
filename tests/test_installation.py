"""Public installation contract. No external network access or browser windows."""
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stderr
from urllib.request import build_opener, ProxyHandler

from omniagent import __version__
from omniagent import doctor


ROOT = Path(__file__).resolve().parents[1]


class InstallationTests(unittest.TestCase):
    def cli(self, *args, expected=0, bare=False):
        proc = subprocess.run([sys.executable, '-B', '-X', 'utf8', *(['-S'] if bare else []),
                               '-m', 'omniagent.doctor', *args],
                              cwd=ROOT, capture_output=True, text=True, encoding='utf8', timeout=30)
        self.assertEqual(proc.returncode,expected,proc.stderr)
        return proc

    def test_core_only_demo_and_version(self):
        self.assertEqual(self.cli('--version', bare=True).stdout.strip(), __version__)
        demo = self.cli('demo', bare=True).stdout
        self.assertIn('BLOCKED CITATION_KEY_MISMATCH',demo)
        self.assertIn('R2 -> R1',demo)
        self.assertIn('Recheck               PASSED',demo)
        self.assertIn('omniagent-evidence[studio]',demo)

    def test_install_hints_and_help(self):
        info = json.loads(self.cli('doctor','--json',bare=True).stdout)
        self.assertEqual(info['Sample verification'],'Passed')
        self.assertIn('[studio]',info['Studio'])
        self.assertIn('[mcp]',info['MCP'])
        for cmd in ('studio','check','serve','mcp','mcp-config'):
            with self.subTest(cmd=cmd):
                self.assertIn('usage:',self.cli(cmd,'--help',bare=True).stdout.lower())
        self.assertIn('[studio]',self.cli('studio','--no-browser',bare=True,expected=2).stderr)

    def test_unified_check_exit_status(self):
        with TemporaryDirectory() as td:
            p = Path(td)
            src, claims = p/'source.csv', p/'claims.csv'
            src.write_text('id,v,n\nA,1,10\nA,2,10\n',encoding='utf8')
            args = ('check','--source',str(src),'--claims',str(claims),'--keys','id:id,v:v',
                    '--value','n:n','--citation','ref','--format','github')
            for ref,expected in [('R2',1),('R1',0)]:
                claims.write_text(f'id,v,n,ref\nA,1,10,{ref}\n',encoding='utf8')
                result = self.cli(*args,expected=expected,bare=True)
                self.assertEqual('CITATION_KEY_MISMATCH' in result.stdout,expected==1)

    def test_invalid_port(self):
        stream=io.StringIO()
        with redirect_stderr(stream),self.assertRaises(SystemExit) as exc:
            doctor.main(['studio','--no-browser','--port','65536'])
        self.assertEqual(exc.exception.code,2)
        self.assertIn('port',stream.getvalue())

    def test_rest_and_mcp_forwarding(self):
        for cmd,module in [('serve','bridge_rest'),('mcp','bridge_mcp')]:
            with patch(f'omniagent.{module}.main', return_value=7) as call:
                self.assertEqual(doctor.main([cmd,'--config','host.json']),7)
                call.assert_called_once_with(['--config','host.json'])

    @unittest.skipIf(doctor._studio_missing(),'Studio dependencies are optional')
    def test_studio_no_browser_local_port(self):
        proc = subprocess.Popen([sys.executable,'-B','-X','utf8','-m','omniagent.doctor',
                                 'studio','--no-browser','--port','0'],
                                cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8')
        try:
            line = proc.stdout.readline()
            self.assertTrue(line.startswith('OmniAgent Studio http://127.0.0.1:'),line)
            url=line.split()[2]
            opener=build_opener(ProxyHandler({}))
            with opener.open(url+'api/ready',timeout=10) as resp:
                self.assertEqual(json.load(resp)['version'],__version__)
            with opener.open(url,timeout=10) as resp:
                self.assertIn(b'OmniAgent',resp.read())
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.communicate(timeout=15)


if __name__=='__main__':
    unittest.main()
