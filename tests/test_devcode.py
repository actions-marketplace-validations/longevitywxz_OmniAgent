import json
import subprocess
import sys
import unittest
from studio.developer import handle
from studio.devcode import generate

def case():
    return {'operation':'replay','task':'job-1',
            'policy':{'source':'year,profit,unit\n2025,91,EUR\n2026,91,EUR\n',
                      'keys':['year'],'value':'profit','unit':'unit','citation':'line',
                      'expected':[{'year':'2026'}]},
            'final':[{'year':'2026','profit':'91','unit':'EUR','line':'R1'}]}

def call(request):
    return handle(json.dumps(request).encode('utf8'))


class ConsoleTest(unittest.TestCase):
    def test_case_to_code(self):
        data = case()
        for line, code in [('R1','CITATION_KEY_MISMATCH'), ('R2','MATCH')]:
            data['final'][0]['line']=line
            raw=call(data)
            self.assertEqual(raw['decision']['code'], code)
            self.assertEqual(raw['timeline'][-1]['name'],'allow' if line=='R2' else 'block')
            self.assertTrue(all(s['duration_ms']>=0 for s in raw['timeline']))
            for mode in ('Python','REST','CLI','LangChain','LangGraph','Deep Agents',
                         'OpenAI SDK','MCP','GitHub Actions','cURL'):
                snippet=generate(mode,raw)
                self.assertIn('omniagent',snippet)
                if mode=='GitHub Actions':
                    self.assertIn('workflow_dispatch',snippet)
                    continue
                compile(snippet,'snippet','exec')
                if mode in ('Python','REST','CLI'):
                    p=subprocess.run([sys.executable,'-B','-c',snippet],
                                     timeout=20,capture_output=True,text=True)
                    self.assertEqual(p.returncode,0,p.stderr)
                    self.assertIn(code,p.stdout)

    def test_load_columns(self):
        d=call(dict(operation='fields',source='a,"b,c"\n1,"2,3"\n'))
        self.assertEqual(d['columns'],['a','b,c'])
        self.assertEqual(d['rows'],[['1','2,3']])
        self.assertRaises(ValueError,call,dict(operation='fields',source='x,x\n1,2\n'))

    def test_policy_routing(self):
        d=case()
        self.assertEqual(call(d)['next'],'block')
        d['options']={'failure':'review','conflict':'block'}
        self.assertEqual(call(d)['next'],'review')
        d['policy']['source']+='2026,72,EUR\n'
        d['final'][0]['line']='R2'
        self.assertEqual(call(d)['next'],'block')
        d['options']['conflict']='allow'
        self.assertRaises(ValueError,call,d)

    def test_health(self):
        h=call({'operation':'health'})
        self.assertEqual(h['Dify']['status'],'disconnected')
        self.assertEqual(h['Python SDK']['status'],'verified')
        self.assertIn('LangChain',h)

    def test_data_cannot_become_workflow_syntax(self):
        d=case()
        d['final'][0]['line']='\n${{ variable }}\nPY\nraise RuntimeError()'
        out=generate('GitHub Actions',call(d))
        self.assertNotIn('${{',out)
        self.assertNotIn('RuntimeError()',out)
        self.assertRaises(ValueError,generate,'other',call(d))
