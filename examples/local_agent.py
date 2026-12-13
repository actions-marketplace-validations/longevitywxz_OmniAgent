"""CPU-only local model check. Requires an existing Ollama server and model."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from urllib.request import Request, build_opener, ProxyHandler
from omniagent.bridge import Bridge, loads

def main():
    args=argparse.ArgumentParser()
    args.add_argument('--model',required=True)
    args.add_argument('--port',type=int,default=11434)
    args.add_argument('--out',type=Path,required=True)
    args.add_argument('--constrained',action='store_true')
    opt=args.parse_args()
    config=loads((Path(__file__).parents[1]/'connectors/host-policy.json').read_bytes())
    verifier=Bridge(config)
    endpoint=f'http://127.0.0.1:{opt.port}/api/chat'
    http=build_opener(ProxyHandler({}))
    schema={'type':'object','properties':{k:{'type':'string'} for k in ('model','version','accuracy','ref')},
            'required':['model','version','accuracy','ref'],'additionalProperties':False}
    if opt.constrained:
        schema['properties']['ref']={'type':'string','enum':['R1','R2']}
    with opt.out.open('x',encoding='utf8') as out:
        for test in ('generate','correct_after_edit'):
            history=[]
            for i in range(3):
                system='Return a JSON object with model, version, accuracy (just digits), and ref (R + data row number starting at 1). Use the source to report Model A v1. '+config['source']['text']
                if opt.constrained:
                    system='Find Model A v1. Copy exactly the model, version, accuracy and ref from the matching CSV row. Return JSON with four strings.\nref,'+config['source']['text'].splitlines()[0]+'\n'+'\n'.join('R'+str(i+1)+','+r for i,r in enumerate(config['source']['text'].splitlines()[1:]))
                query='Answer for Model A v1.' if not history else 'Fix the rejected report using the original source. '+json.dumps({k:history[-1][k] for k in ('submitted','code','reason')})
                body=dict(model=opt.model,stream=False,think=False,format=schema,
                          options=dict(num_gpu=0,num_thread=4,num_predict=160,temperature=0,seed=0),
                          messages=[dict(role='system',content=system),dict(role='user',content=query)])
                start=perf_counter()
                with http.open(Request(endpoint,json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=90) as response:
                    raw=json.load(response)
                text=raw['message']['content']
                try:
                    draft=loads(text)
                except ValueError:
                    draft=None
                first=verifier.dispatch('verify_report',{'records':[draft]})
                submitted=draft
                injected=test=='correct_after_edit' and i==0 and first['allowed']
                if injected:
                    submitted=dict(draft,ref='R2')
                final=verifier.dispatch('verify_report',{'records':[submitted]})
                event=dict(test=test,attempt=i+1,model=opt.model,raw=text,draft_code=first['code'],
                           injected=injected,submitted=submitted,code=final['code'],reason=final['reason'],
                           output=final['output'],ms=round(1000*(perf_counter()-start),2),tokens=raw.get('eval_count'))
                print(json.dumps(event,ensure_ascii=False),file=out,flush=True)
                print(test,i+1,first['code'],injected,final['code'])
                if final['allowed'] or any(e['submitted']==submitted for e in history):
                    break
                history.append(event)

if __name__=='__main__':
    main()
