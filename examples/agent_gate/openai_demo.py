"""Real Runner/output guardrail over an explicit controlled offline Model."""
import asyncio
import json
from agents import Agent,Runner,RunConfig,OutputGuardrailTripwireTriggered,function_tool
from omniagent.frameworks import output_guardrail,offline_model
from .common import gate,records


async def smoke():
    checker=gate();outcomes=[]
    for ref in ('1','2'):
        agent=Agent(name='Controlled offline report',model=offline_model(records(ref)),
                    output_guardrails=[output_guardrail(checker)])
        try:
            result=await Runner.run(agent,'Return controlled report',run_config=RunConfig(tracing_disabled=True))
            outcomes.append(checker.check(result.final_output).allowed)
        except OutputGuardrailTripwireTriggered:outcomes.append(False)
    assert outcomes==[True,False],outcomes
    draft_checks=[]
    @function_tool
    def check_draft(records_json:str)->str:
        """Preview the draft only; the native guardrail rechecks the final output."""
        decision=checker.check(records_json);draft_checks.append(decision.allowed)
        return json.dumps(decision.to_dict())
    changed=Agent(name='Controlled changed final',model=offline_model(records('2'),tool_records=records('1')),
                  tools=[check_draft],output_guardrails=[output_guardrail(checker)])
    blocked=False
    try:await Runner.run(changed,'Verify draft then emit changed final',run_config=RunConfig(tracing_disabled=True))
    except OutputGuardrailTripwireTriggered:blocked=True
    assert draft_checks==[True] and blocked
    return dict(framework='openai-agents',model='controlled_offline_fixture',runner_outcomes=outcomes,
                draft_tool_allowed=draft_checks,changed_final_blocked=blocked)


if __name__=='__main__':print(json.dumps(asyncio.run(smoke())))
