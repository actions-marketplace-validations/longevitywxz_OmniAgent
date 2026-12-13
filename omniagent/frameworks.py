"""Optional native framework adapters; all imports are lazy."""
from typing import TypedDict
from .policy import canonical


class EvidenceGate:
    def __init__(self,gate,*,on_mismatch='repair',on_missing='retrieve',on_conflict='review',max_retries=2):
        if type(max_retries) is not int or not 0<=max_retries<=100:raise ValueError('max_retries须为0至100整数。')
        self.gate=gate;self.on_mismatch=on_mismatch;self.on_missing=on_missing;self.on_conflict=on_conflict;self.max_retries=max_retries
    def __call__(self,state):
        tries=state.get('gate_attempts',0)
        if type(tries) is not int or tries<0:raise ValueError('gate_attempts必须为非负整数。')
        decision=self.gate.check(state.get('records'));tries+=1
        code=decision.code
        if decision.allowed:route='deliver'
        elif tries>self.max_retries:route='review'
        elif code.startswith('JOIN_') or code in ('GROUP_CONFLICT','SOURCE_VALUE_UNSUPPORTED','VALIDATOR_ERROR'):route=self.on_conflict
        elif 'MISSING' in code or code in ('CITATION_INVALID','KEY_NOT_FOUND'):route=self.on_missing
        else:route=self.on_mismatch
        return dict(decision=decision.to_dict(),gate_attempts=tries,route=route,output=decision.output)


class GateState(TypedDict,total=False):
    records:list[dict[str,str]]
    decision:dict
    evidence:dict
    route:str
    gate_attempts:int
    output:list[dict[str,str]]|None
    delivered:bool


def make_graph(gate,generate,retrieve,repair,*,max_retries=2):
    """Real StateGraph: callbacks return records/evidence; final node rechecks."""
    from langgraph.graph import StateGraph,START,END
    graph=StateGraph(GateState)
    graph.add_node('generate',lambda state:{'records':generate(state)})
    graph.add_node('verify',EvidenceGate(gate,max_retries=max_retries))
    graph.add_node('retrieve',lambda state:{'evidence':retrieve(state)})
    graph.add_node('repair',lambda state:{'records':repair(state)})
    def deliver(state):
        final=gate.check(state['records'])
        return dict(delivered=final.allowed,decision=final.to_dict(),output=final.output)
    graph.add_node('deliver',deliver);graph.add_node('review',lambda state:{'delivered':False,'output':None})
    graph.add_edge(START,'generate');graph.add_edge('generate','verify')
    graph.add_conditional_edges('verify',lambda state:state['route'])
    graph.add_edge('retrieve','repair');graph.add_edge('repair','verify')
    graph.add_edge('deliver',END);graph.add_edge('review',END)
    return graph.compile()


def output_guardrail(gate):
    from agents import output_guardrail as native,GuardrailFunctionOutput
    @native
    async def omniagent_evidence_guardrail(context,agent,output):
        decision=gate.check(output)
        return GuardrailFunctionOutput(output_info=decision.to_dict(),tripwire_triggered=not decision.allowed)
    return omniagent_evidence_guardrail


def offline_model(records,*,tool_records=None):
    """Controlled fixture Model for Runner tests; not a natural language model."""
    from agents import Model,ModelResponse,Usage
    from openai.types.responses import ResponseOutputMessage,ResponseOutputText,ResponseFunctionToolCall
    frozen=canonical(records)
    class ControlledOfflineModel(Model):
        label='controlled_offline_fixture'
        called=False
        async def get_response(self,*args,**kwargs):
            if tool_records is not None and not self.called:
                self.called=True
                return ModelResponse(output=[ResponseFunctionToolCall(id='offline-tool-call',call_id='offline-check-draft',
                    name='check_draft',arguments=canonical({'records_json':canonical(tool_records)}),
                    type='function_call',status='completed')],usage=Usage(requests=1),response_id='offline-draft-response')
            return ModelResponse(output=[ResponseOutputMessage(id='offline-fixture',role='assistant',type='message',
                status='completed',content=[ResponseOutputText(type='output_text',text=frozen,annotations=[])])],
                usage=Usage(requests=1),response_id='controlled-offline-response')
        async def stream_response(self,*args,**kwargs):
            if False:yield None
            raise NotImplementedError('受控示例仅测试Runner.run非流式输出。')
    return ControlledOfflineModel()
