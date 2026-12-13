import asyncio
import importlib.util
import unittest
from examples.guard_frameworks import smoke


class FrameworkChecks(unittest.TestCase):
    def check_host(self,name,module):
        if importlib.util.find_spec(module) is None:self.skipTest('Optional host SDK: '+name)
        result=asyncio.run(smoke(name));self.assertTrue(result['allowed']);self.assertEqual(result['attempts'],2)
    def test_deepagents(self):self.check_host('deepagents','deepagents')
    def test_langchain(self):self.check_host('langchain','langchain_core')
    def test_langgraph(self):self.check_host('langgraph','langgraph')
    def test_openai(self):self.check_host('openai','agents')
