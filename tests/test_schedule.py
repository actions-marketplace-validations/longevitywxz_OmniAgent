import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from omniagent.gate import Gate
from omniagent.schedule import run_batch


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'examples' / 'agent_gate'


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.indir = root/'输入 文件'
        self.out = root/'out'
        self.indir.mkdir()
        self.good = (BASE/'good.json').read_text('utf8')
        self.path = self.indir/'report.json'
        self.path.write_text(self.good, encoding='utf8')
        self.policy = BASE/'policy.json'

    def batch(self, **kw):
        return run_batch(self.policy, self.indir, self.out, **kw)

    def test_mixed_replay_and_revert(self):
        (self.indir/'wrong.md').write_bytes((BASE/'README.md').read_bytes())
        a = self.batch()
        self.assertEqual(a['exit_code'],1)
        self.assertEqual((a['checked'],a['reused']), (2,0))
        self.assertTrue(a['reports'][0]['allowed'])
        bad = a['reports'][1]
        self.assertEqual(bad['code'],'CITATION_KEY_MISMATCH')
        detail = json.loads((self.out/bad['result']).read_text('utf8'))
        self.assertIsNone(detail['decision']['output'])
        self.assertTrue(detail['decision']['issues'][0]['claim_locator']['line'])
        with patch('omniagent.schedule.Gate.check_file',side_effect=AssertionError('duplicate call')):
            b = self.batch()
        self.assertEqual((b['exit_code'],b['checked'],b['reused']),(1,0,2))
        self.path.write_text(self.good.replace('"ref":"1"','"ref":"2"'),encoding='utf8')
        c = self.batch()
        changed = c['reports'][0]
        self.assertEqual((c['checked'],changed['version'],changed['previous_code']), (1,2,'MATCH'))
        self.assertFalse(changed['allowed'])
        self.path.write_text(self.good,encoding='utf8')
        self.assertEqual(self.batch()['reports'][0]['version'],3)
        self.assertEqual(len(list((self.out/'history').glob('*.json'))),4)
        self.assertEqual(json.loads((self.out/'latest.json').read_text('utf8'))['exit_code'],1)

    def test_utc_periods(self):
        def now(y,m,d):
            return datetime(y,m,d,tzinfo=timezone.utc)
        for period,a,b,c in [
            ('daily',now(2025,1,3),now(2025,1,3),now(2025,1,4)),
            ('weekly',now(2025,12,31),now(2026,1,4),now(2026,1,5)),
            ('monthly',now(2026,2,1),now(2026,2,28),now(2026,3,1)),
        ]:
            with self.subTest(period=period):
                self.assertEqual(self.batch(period=period,now=a)['checked'],1)
                self.assertEqual(self.batch(period=period,now=b)['checked'],0)
                self.assertEqual(self.batch(period=period,now=c)['checked'],1)
        with self.assertRaises(ValueError):
            self.batch(now=datetime(2025,1,4))
        with self.assertRaises(ValueError):
            self.batch(period='yearly')

    def test_source_and_policy_invalidate(self):
        clone = self.indir.parent/'policy'
        shutil.copytree(BASE,clone)
        self.policy = clone/'policy.json'
        self.assertEqual(self.batch()['exit_code'],0)
        data = clone/'results.csv'
        data.write_bytes(data.read_bytes().replace(b'91',b'81'))
        x = self.batch()
        self.assertEqual((x['exit_code'],x['reports'][0]['version']),(1,2))
        policy = json.loads(self.policy.read_text('utf8'))
        policy['name']='edited'
        self.policy.write_text(json.dumps(policy),encoding='utf8')
        self.assertEqual(self.batch()['reports'][0]['version'],3)

    def test_incomplete_inputs_fail_closed(self):
        (self.indir/'broken.json').write_text('{',encoding='utf8')
        (self.indir/'unknown.bin').write_bytes(b'binary')
        result = self.batch()
        self.assertEqual((result['exit_code'],result['errors']),(2,2))
        self.assertEqual(result['reports'][1]['code'],'MATCH')
        self.assertEqual(self.batch(pattern='report*.json')['exit_code'],0)
        self.assertEqual(self.batch(pattern='*.csv')['exit_code'],2)
        with self.assertRaises(ValueError):
            run_batch(self.policy,self.indir,self.indir)
        with self.assertRaises(ValueError):
            self.batch(pattern='../*.json')

    def test_parallel_reuse_and_missing_export(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            x,y = list(pool.map(lambda _: self.batch(), ('a','b')))
        self.assertEqual(x['checked']+y['checked'],1)
        saved = self.out/x['reports'][0]['result']
        original = saved.read_bytes()
        saved.unlink()
        self.assertEqual(self.batch()['reused'],1)
        self.assertEqual(saved.read_bytes(),original)

    def test_report_replaced_during_read(self):
        read = Gate.check_file
        def replace(gate, path):
            outcome = read(gate,path)
            self.path.write_text('[]',encoding='utf8')
            return outcome
        with patch.object(Gate,'check_file',replace):
            failed = self.batch()
        self.assertEqual(failed['exit_code'],2)
        self.assertEqual(failed['allowed'],0)
        self.assertEqual(list((self.out/'history').glob('*.json')),[])
        self.assertEqual(self.batch()['exit_code'],1)

    def test_cli_and_bounded_foreground(self):
        args = [sys.executable,'-B','-X','utf8','-m','omniagent.schedule',
                '--policy',str(self.policy),'--input',str(self.indir),'--output',str(self.out)]
        def cli(*opts):
            return subprocess.run(args+list(opts),capture_output=True,encoding='utf8',cwd=ROOT,timeout=25)
        ok = cli('--period','daily','--watch','--interval','1','--cycles','2')
        self.assertEqual(ok.returncode,0,ok.stderr)
        self.assertEqual([json.loads(line)['reused'] for line in ok.stdout.splitlines()],[0,1])
        self.assertEqual(json.loads(cli('--period','daily').stdout)['reused'],1)
        self.path.write_text('[]',encoding='utf8')
        self.assertEqual(cli().returncode,1)
        self.path.write_text('bad JSON',encoding='utf8')
        self.assertEqual(cli().returncode,2)
        self.assertEqual(cli('--watch','--interval','0').returncode,2)
