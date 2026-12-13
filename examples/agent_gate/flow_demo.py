"""Persistent controlled correction example. Writes only the supplied database."""
import argparse
import asyncio
import json
from omniagent.flow import Step,run,Limits
from .common import gate,records


class ControlledAgent:
    controlled=True
    version='controlled-fixture-1'
    async def generate(self,context):return Step(records('2'))
    async def retrieve(self,context):return Step(context['host_evidence'])
    async def repair(self,context):return Step(records('1'))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--store',required=True);parser.add_argument('--task-id',default='controlled-demo')
    args=parser.parse_args()
    result=asyncio.run(run(gate(),ControlledAgent(),store=args.store,task_id=args.task_id,limits=Limits()))
    assert result['status']=='DELIVERED'
    print(json.dumps(dict(run_id=result['run_id'],status=result['status'],code=result['code'],model='controlled_fixture')))


if __name__=='__main__':main()
