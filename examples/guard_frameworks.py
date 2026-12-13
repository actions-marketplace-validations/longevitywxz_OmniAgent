"""Real host SDKs over controlled offline responses, never provider/model APIs."""
import argparse
import asyncio
import json
from omniagent.guard import EvidenceGuard


def records(wrong=False):return [dict(model='Model A',version='v1',accuracy='91',ref='2' if wrong else '1'),dict(model='Model A',version='v2',accuracy='91',ref='2')]


async def smoke(name):
    guard=EvidenceGuard.from_file('examples/guard_fixtures/results.csv',keys=['model','version'],value='accuracy')
    if name in ('langchain','langgraph'):
        from langchain_core.messages import AIMessage
        count=0
        def respond(payload):
            nonlocal count
            count+=1
            return {'messages':[AIMessage(content=json.dumps(records(count==1)))]}
        if name=='langchain':
            from langchain_core.runnables import RunnableLambda
            agent=RunnableLambda(respond)
        else:
            from langgraph.graph import StateGraph,START,END
            from typing import TypedDict
            class State(TypedDict):messages:list
            graph=StateGraph(State);graph.add_node('controlled_host',respond);graph.add_edge(START,'controlled_host');graph.add_edge('controlled_host',END);agent=graph.compile()
    elif name=='deepagents':
        from deepagents import create_deep_agent
        from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
        from langchain_core.messages import AIMessage
        class ControlledChat(FakeMessagesListChatModel):
            def bind_tools(self,tools,**kwargs):return self
        model=ControlledChat(responses=[AIMessage(content=json.dumps(records(True))),AIMessage(content=json.dumps(records()))])
        agent=create_deep_agent(model=model,tools=[])
    elif name=='openai':
        from agents import Agent,Model,ModelResponse,Usage
        from openai.types.responses import ResponseOutputMessage,ResponseOutputText
        class ControlledModel(Model):
            calls=0
            async def get_response(self,*args,**kwargs):
                self.calls+=1
                text=json.dumps(records(self.calls==1))
                return ModelResponse(output=[ResponseOutputMessage(id='offline',type='message',role='assistant',status='completed',content=[ResponseOutputText(type='output_text',text=text,annotations=[])])],usage=Usage(requests=1),response_id='offline')
            async def stream_response(self,*args,**kwargs):
                if False:yield None
                raise NotImplementedError
        agent=Agent(name='Controlled offline host',model=ControlledModel())
    else:raise ValueError('Unknown framework')
    result=await guard.arun(agent,'Report every model/version with a source reference.',max_retries=2)
    assert result.allowed and result.attempts==2,result.to_dict()
    return dict(framework=name,model='controlled_offline_fixture',allowed=result.allowed,attempts=result.attempts,codes=[r['code'] for r in result.history])


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('framework',choices=['deepagents','langchain','langgraph','openai'])
    print(json.dumps(asyncio.run(smoke(parser.parse_args().framework))))
