"""Durable correction loop whose generate/repair call real offline SDK Runner."""
import argparse
import asyncio
import json
from agents import Agent,Runner,RunConfig
from omniagent.frameworks import offline_model,output_guardrail
from omniagent.flow import run,Step
from omniagent.policy import parse
from .common import gate,records


class OfflineRunnerAgent:
    controlled=True
    version='openai-sdk-controlled-fixture-1'
    def __init__(self,checker):self.checker=checker
    async def generate(self,context):
        agent=Agent(name='Controlled draft',model=offline_model(records('2')))
        result=await Runner.run(agent,'Emit controlled draft',run_config=RunConfig(tracing_disabled=True))
        return Step(parse(result.final_output))
    async def retrieve(self,context):return Step(context['host_evidence'])
    async def repair(self,context):
        agent=Agent(name='Controlled repair',model=offline_model(records('1')),
                    output_guardrails=[output_guardrail(self.checker)])
        result=await Runner.run(agent,'Emit controlled correction',run_config=RunConfig(tracing_disabled=True))
        return Step(parse(result.final_output))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--store',required=True);args=parser.parse_args()
    checker=gate()
    result=asyncio.run(run(checker,OfflineRunnerAgent(checker),store=args.store,task_id='controlled-runner-flow'))
    assert result['status']=='DELIVERED'
    print(json.dumps(dict(status=result['status'],code=result['code'],model='controlled_offline_fixture',run_id=result['run_id'])))


if __name__=='__main__':main()
