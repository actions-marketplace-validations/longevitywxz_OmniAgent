import importlib.util
import json
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path
from omniagent.doctor import diagnose,mcp_config
from omniagent.rules import (UnitValidator, DateValidator, VersionValidator,
                             ToleranceValidator, CoverageValidator, CitationValidator)
from omniagent.gate import Gate
from omniagent.policy import Policy
from studio.developer import replay

ROOT=Path(__file__).resolve().parents[1]

class DeveloperChecks(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('agents'),'Optional OpenAI Agents SDK')
    def test_developer_console_runs_native_offline_example(self):
        from studio.developer import demo
        actual=demo('openai')
        self.assertTrue(actual['changed_final_blocked'])
        self.assertEqual(actual['draft_tool_allowed'],[True])


    def test_doctor(self):
        self.assertEqual(diagnose()['Sample verification'],'Passed')
        config=ROOT/'connectors/host-policy.json'
        codex=tomllib.loads(mcp_config('codex',config))['mcp_servers']['omniagent']
        self.assertEqual(Path(codex['cwd']),ROOT.resolve())
        self.assertEqual(Path(codex['args'][-1]),config.resolve())

        for name in ('claude','cursor','vscode'):
            self.assertIn('omniagent.bridge_mcp',json.dumps(json.loads(mcp_config(name,config))))

    def test_rules(self):
        v=DateValidator('date','2024-01-01','2024-12-31')
        self.assertTrue(v.accept('2024-02-29'))
        self.assertFalse(v.accept('2024-02-30'))
        pol=Policy.from_file(ROOT/'examples/agent_gate/policy.json')
        self.assertFalse(Gate(pol).check(pol.load_claims()).allowed)
        records=json.loads((ROOT/'examples/agent_gate/good.json').read_text('utf8'))
        gate=Gate(pol,validators=[VersionValidator(),UnitValidator('latency_unit',['ms']),
                                 ToleranceValidator('accuracy','90','1'),CoverageValidator(1)])
        self.assertTrue(gate.check(records).allowed)
        self.assertFalse(Gate(pol,validators=[CoverageValidator(2)]).check(records).allowed)
        self.assertFalse(Gate(pol,validators=[UnitValidator('latency_unit',['s'])]).check(records).allowed)
        self.assertFalse(Gate(pol,validators=[CitationValidator()]).check([dict(records[0],ref='1')]).allowed)
        self.assertFalse(gate.check([dict(records[0],accuracy='90')]).allowed)

    def test_replay_all(self):
        log=(ROOT/'studio/static/traces.jsonl').read_text('utf8').splitlines()
        self.assertEqual(len(log),48)
        for line in log:
            x=json.loads(line)
            keys=x['keys']
            expected=[{k:r[k] for k in keys} for r in x['source'][:2]]
            policy=dict(source=x['source'],keys=keys,expected=expected,unit='unit',value='p95' if x['family']=='api' else 'accuracy')
            r=replay(dict(task=x['id'],policy=policy,draft=x['draft'],final=x['submitted']))
            self.assertEqual(r['decision']['code'],x['final']['code'],x['id'])
            self.assertEqual(r['decision']['allowed'],x['expected'],x['id'])

    def test_module_command(self):
        p=subprocess.run([sys.executable,'-B','-m','omniagent.policy','check','examples/agent_gate/policy.json','--records','examples/agent_gate/good.json'],
                         cwd=ROOT,capture_output=True,timeout=15)
        self.assertEqual(p.returncode,0,p.stdout[:250])
        self.assertTrue(json.loads(p.stdout)['allowed'])
