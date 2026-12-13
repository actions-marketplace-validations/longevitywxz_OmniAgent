import importlib.util
import unittest

from omniagent.frameworks import EvidenceGate
from tests.test_gate import gate,good


class FrameworkChecks(unittest.TestCase):
    def test_reusable_node_routes_and_bounds_retries(self):
        node=EvidenceGate(gate(),max_retries=1)
        first=node({'records':good('2')})
        self.assertEqual(first['route'],'repair')
        second=node({'records':good('2'),'gate_attempts':first['gate_attempts']})
        self.assertEqual(second['route'],'review');self.assertIsNone(second['output'])
        self.assertEqual(node({'records':good()})['route'],'deliver')

    @unittest.skipUnless(importlib.util.find_spec('langgraph'),'Optional LangGraph')
    def test_real_state_graph_repair_and_delivery(self):
        from omniagent.frameworks import make_graph
        checker=gate()
        graph=make_graph(checker,lambda state:good('2'),lambda state:checker.evidence(),lambda state:good())
        result=graph.invoke({})
        self.assertTrue(result['delivered']);self.assertEqual(result['gate_attempts'],2)

    @unittest.skipUnless(importlib.util.find_spec('agents'),'Optional OpenAI Agents SDK')
    def test_real_runner_native_output_guardrail_offline_model(self):
        import asyncio
        from agents import Agent,Runner,RunConfig,OutputGuardrailTripwireTriggered
        from omniagent.frameworks import output_guardrail,offline_model
        async def exercise():
            checker=gate()
            for ref in ('1','2'):
                agent=Agent(name='Controlled fixture',model=offline_model(good(ref)),output_guardrails=[output_guardrail(checker)])
                if ref=='1':
                    result=await Runner.run(agent,'Emit controlled report',run_config=RunConfig(tracing_disabled=True))
                    self.assertTrue(checker.check(result.final_output).allowed)
                else:
                    with self.assertRaises(OutputGuardrailTripwireTriggered):
                        await Runner.run(agent,'Emit wrong reference',run_config=RunConfig(tracing_disabled=True))
        asyncio.run(exercise())

    @unittest.skipUnless(importlib.util.find_spec('agents'),'Optional Agents')
    def test_runner_tool_passes_but_actual_changed_final_is_blocked(self):
        import asyncio
        from examples.agent_gate.openai_demo import smoke
        result=asyncio.run(smoke())
        self.assertEqual(result['draft_tool_allowed'],[True]);self.assertTrue(result['changed_final_blocked'])

    @unittest.skipUnless(importlib.util.find_spec('agents'),'Optional Agents')
    def test_real_runner_inside_durable_correction_flow(self):
        import asyncio
        from omniagent.flow import run,Store
        from examples.agent_gate.runner_flow import OfflineRunnerAgent
        from examples.agent_gate.common import gate as example_gate
        checker=example_gate();store=Store(':memory:')
        try:
            result=asyncio.run(run(checker,OfflineRunnerAgent(checker),store=store,task_id='sdk-flow'))
            self.assertEqual(result['status'],'DELIVERED');self.assertEqual(result['attempts'],2)
            self.assertTrue(checker.check(result['output']).allowed)
            self.assertTrue(result['agent_history'][0]['controlled'])
        finally:store.close()
