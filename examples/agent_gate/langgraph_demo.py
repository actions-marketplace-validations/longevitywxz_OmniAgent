"""Controlled fixtures in a real StateGraph; no LLM or external action."""
import json
from omniagent.frameworks import make_graph
from .common import gate,records


def main():
    checker=gate()
    graph=make_graph(checker,lambda state:records('2'),lambda state:checker.evidence(),lambda state:records('1'))
    result=graph.invoke({})
    assert result['delivered'] is True and result['gate_attempts']==2
    print(json.dumps(dict(framework='langgraph',model='controlled_fixture',delivered=True,checks=result['gate_attempts'])))


if __name__=='__main__':main()
