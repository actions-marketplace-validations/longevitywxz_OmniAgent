import copy
import importlib.util
import unittest
import subprocess
import sys
import json

from omniagent.gate import Gate,Decision
from omniagent.policy import Policy,parse
from omniagent.gate_validators import BaseValidator,ValidationResult,MetricRangeValidator,PatternValidator


def config():
    return dict(schema=1,sources={
        'results':dict(name='results.csv',text='run_id,accuracy,latency,unit\nr1,91,72,ms\nr2,91,72,ms\n'),
        'config':dict(name='config.json',text='[{"run_id":"r1","model":"A","version":"v1"},{"run_id":"r2","model":"A","version":"v2"}]'),
        'logs':dict(name='inference.log',text='{"run_id":"r1","hardware":"CPU"}\n{"run_id":"r2","hardware":"GPU"}\n')},
        join=dict(base='results',keys=['run_id']),identity=['model','version','hardware'],
        metrics=[dict(name='accuracy',value='accuracy'),dict(name='latency',value='latency',unit='unit')],
        expected=[dict(model='A',version='v1',hardware='CPU')])


def good(ref='1'):
    return [dict(model='A',version='v1',hardware='CPU',accuracy='91',latency='72',unit='ms',ref=ref)]


def gate(cfg=None,**kwargs):return Gate(Policy.from_dict(config() if cfg is None else cfg),**kwargs)


class GateChecks(unittest.TestCase):
    def test_module_cli_in_clean_stdlib_subprocess_both_decisions(self):
        prefix=[sys.executable,'-S','-B','-m','omniagent.policy','check','examples/agent_gate/policy.json']
        rejected=subprocess.run(prefix,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(rejected.returncode,1,rejected.stderr+rejected.stdout)
        self.assertEqual(json.loads(rejected.stdout)['code'],'CITATION_KEY_MISMATCH')
        allowed=subprocess.run(prefix+['--records','examples/agent_gate/good.json'],capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(allowed.returncode,0,allowed.stderr+allowed.stdout)
        self.assertTrue(json.loads(allowed.stdout)['allowed'])

    @unittest.skipUnless(importlib.util.find_spec('yaml'),'Optional PyYAML')
    def test_yaml_module_cli_when_dependency_ready(self):
        run=subprocess.run([sys.executable,'-B','-m','omniagent.policy','check','examples/agent_gate/policy.yaml'],
                           capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(run.returncode,1,run.stderr+run.stdout)
        self.assertEqual(json.loads(run.stdout)['code'],'CITATION_KEY_MISMATCH')

    def test_unified_decision_multimetric_proof_and_independent_copies(self):
        checker=gate();candidate=good();decision=checker.check(candidate)
        self.assertTrue(decision.allowed);self.assertEqual(decision.status,'ALLOW')
        self.assertEqual(len(decision.checks),2)
        self.assertEqual({r['source'] for r in decision.evidence['rows']},{'results','config','logs'})
        self.assertEqual(next(r['line'] for r in decision.evidence['rows'] if r['source']=='logs'),1)
        self.assertTrue(any(r['pointer']=='/0' for r in decision.evidence['rows']))
        candidate[0]['latency']='100';output=decision.output;output[0]['latency']='wrong'
        self.assertEqual(decision.output[0]['latency'],'72')
        with self.assertRaises(AttributeError):decision.allowed=False

    def test_wrong_version_or_hardware_same_value_never_passes(self):
        decision=gate().check(good('2'))
        self.assertFalse(decision.allowed);self.assertEqual(decision.code,'CITATION_KEY_MISMATCH')
        self.assertIsNone(decision.output)
        self.assertTrue(all(i['locators'] for i in decision.issues))

    def test_metrics_cannot_be_combined_from_different_runs(self):
        cfg=config();cfg['sources']['results']['text']='run_id,accuracy,latency,unit\nr1,91,70,ms\nr2,90,72,ms\n'
        decision=gate(cfg).check(good())
        self.assertFalse(decision.allowed)
        self.assertTrue(any(i['metric']=='latency' and i['code']=='VALUE_MISMATCH' for i in decision.issues))

    def test_join_not_by_position_missing_duplicate_and_conflicting_keys(self):
        for text,code in [('[{"run_id":"r2","model":"A","version":"v2"}]','JOIN_NOT_FOUND'),
                          ('[{"run_id":"r1","model":"A","version":"v1"},{"run_id":"r1","model":"A","version":"v1"}]','JOIN_AMBIGUOUS'),
                          ('[{"run_id":"N/A","model":"A","version":"v1"}]','JOIN_KEY_MISSING')]:
            cfg=config();cfg['sources']['config']['text']=text
            result=gate(cfg).check(good());self.assertFalse(result.allowed)
            self.assertIn(code,[i['code'] for i in result.issues]);self.assertTrue(result.evidence['rows'])
        cfg=config();cfg['sources']['logs']['text']='{"run_id":"r1","hardware":"CPU","version":"v2"}\n{"run_id":"r2","hardware":"GPU","version":"v2"}\n'
        self.assertEqual(gate(cfg).check(good()).code,'JOIN_FIELD_CONFLICT')

    def test_join_source_order_does_not_change_associations(self):
        cfg=config();cfg['sources']['config']['text']='[{"run_id":"r2","model":"A","version":"v2"},{"run_id":"r1","model":"A","version":"v1"}]'
        self.assertTrue(gate(cfg).check(good()).allowed)
        cfg=config();cfg['join']['keys']=['run_id','hardware']
        with self.assertRaises(ValueError):Policy.from_dict(cfg)

    def test_composite_join_requires_every_component(self):
        cfg=dict(schema=1,sources={
            'r':dict(name='r.csv',text='run,seed,value\nx,1,10\nx,2,10\n'),
            'e':dict(name='e.csv',text='run,seed,version\nx,1,v1\nx,2,v2\n')},
            join=dict(base='r',keys=['run','seed']),identity=['run','seed','version'],
            metrics=[dict(name='score',value='value')],expected=[dict(run='x',seed='1',version='v1')])
        row=[dict(run='x',seed='1',version='v1',value='10',ref='1')]
        self.assertTrue(gate(cfg).check(row).allowed)
        cfg['join']['keys']=['run']
        self.assertEqual(gate(cfg).check(row).code,'JOIN_AMBIGUOUS')

    def test_complete_coverage_and_exact_candidate_contract(self):
        checker=gate()
        self.assertEqual(checker.check([]).code,'MISSING_ITEM')
        self.assertEqual(checker.check(good()+good()).code,'DUPLICATE_ITEM')
        candidate=good();candidate[0]['extra']='x'
        self.assertEqual(checker.check(candidate).code,'UNKNOWN_FIELD')
        candidate=good();del candidate[0]['latency']
        self.assertEqual(checker.check(candidate).code,'MISSING_FIELD')
        candidate=good();candidate[0]['version']='v3'
        self.assertEqual(checker.check(candidate).code,'OUT_OF_SCOPE')

    def test_exact_values_unknowns_units_and_blank_references(self):
        checker=gate()
        self.assertEqual(checker.check(good('')).code,'CITATION_INVALID')
        for field,value,code in [('accuracy','9.1e1','VALUE_MISMATCH'),('unit','s','UNIT_MISMATCH'),
                                  ('version','N/A','CLAIM_KEY_MISSING'),('latency','N/A','CLAIM_VALUE_MISSING')]:
            row=good();row[0][field]=value
            self.assertEqual(checker.check(row).code,code)

    def test_frozen_policy_and_validator_configuration(self):
        cfg=config();policy=Policy.from_dict(cfg);checker=Gate(policy)
        cfg['expected'].clear();policy._expected.clear()
        self.assertTrue(checker.check(good()).allowed)
        validator=MetricRangeValidator('accuracy','0','90');checker=gate(validators=[validator])
        validator.maximum='100'
        self.assertEqual(checker.check(good()).code,'METRIC_OUT_OF_RANGE')

    def test_custom_validators_add_rejection_never_override_core(self):
        class Allow(BaseValidator):
            def validate(self,records,evidence):return ValidationResult(True)
        class Broken(BaseValidator):
            def validate(self,records,evidence):raise RuntimeError('broken')
        self.assertEqual(gate(validators=[Allow()]).check(good('2')).code,'CITATION_KEY_MISMATCH')
        self.assertEqual(gate(validators=[Broken()]).check(good()).code,'VALIDATOR_ERROR')
        self.assertEqual(gate(validators=[PatternValidator('version',r'v[0-9]+')]).check(good()).code,'MATCH')
        self.assertNotEqual(gate(validators=[MetricRangeValidator('accuracy','0','100')]).policy_sha,
                            gate(validators=[MetricRangeValidator('accuracy','0','90')]).policy_sha)

    def test_no_silent_source_broadcast_or_disabled_rules(self):
        cfg=config();del cfg['join']
        with self.assertRaises(ValueError):Policy.from_dict(cfg)
        for change in [dict(rules={'require_citation':False}),dict(on_failure={'action':'allow'})]:
            cfg=config();cfg.update(change)
            with self.assertRaises(ValueError):Policy.from_dict(cfg)

    def test_json_numbers_preserve_precision_and_exponent_tokens(self):
        from omniagent.policy import read_source
        raw=b'[{"run":"x","number":10.00000000000000000000000000001}]'
        self.assertEqual(read_source(raw,'s.json')['rows'][0][1],'10.00000000000000000000000000001')
        raw=b'[{"run":"x","number":1e3}]'
        self.assertEqual(read_source(raw,'s.json')['rows'][0][1],'1e3')
        with self.assertRaises(ValueError):parse('{"x":1,"x":2}')

    def test_json_declarative_ci_file_locations_and_nested_field_mapping(self):
        from pathlib import Path
        policy=Policy.from_file(Path('examples/agent_gate/policy.json'))
        result=Gate(policy).check_file()
        self.assertEqual(result.code,'CITATION_KEY_MISMATCH')
        self.assertEqual(result.issues[0]['claim_locator']['line'],7)
        self.assertTrue(any(loc['file']=='inference.log' and loc['line']==2 for loc in result.issues[0]['locators']))
        from omniagent.policy import read_source
        item=read_source(b'{"run":"x","env":{"gpu":"CPU"}}','e.json',mapping={'run_id':'run','hardware':'env.gpu'})
        self.assertEqual(item['rows'],[['x','CPU']])

    def test_explicit_kv_logs_preserve_quoted_values_and_reject_partial_tokens(self):
        from omniagent.policy import read_source
        parsed=read_source(b'run_id=r1 hardware="CPU A" precision=fp32\n','i.log','kvlog')
        self.assertEqual(parsed['rows'],[['r1','CPU A','fp32']]);self.assertEqual(parsed['lines'],[1])
        for raw in (b'run_id=x run_id=y',b'run_id=x unexplained'):
            with self.assertRaises(ValueError):read_source(raw,'i.log','kvlog')

    @unittest.skipUnless(importlib.util.find_spec('yaml'),'Optional PyYAML')
    def test_strict_yaml_duplicate_alias_and_unsafe_tags_reject(self):
        for text in ('a: 1\na: 2','a: &x hi\nb: *x','!!python/object:os.system {}','a: [broken'):
            with self.subTest(text=text),self.assertRaises(ValueError):parse(text,'yaml')
