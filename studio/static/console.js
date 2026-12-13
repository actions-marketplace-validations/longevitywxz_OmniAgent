'use strict';
const $=id=>document.getElementById(id),pretty=x=>JSON.stringify(x,null,2),clone=x=>structuredClone(x);
const esc=s=>String(s??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
const initial={task:'release-91',policy:{source:'model,version,accuracy\nModel A,v1,91\nModel A,v2,91\n',keys:['model','version'],value:'accuracy',unit:null,citation:'ref',expected:[{model:'Model A',version:'v1'}]},
 draft:[{model:'Model A',version:'v1',accuracy:'91',ref:'R1'}],final:[{model:'Model A',version:'v1',accuracy:'91',ref:'R2'}]};
let data,active,local=[],fixtures=[],tab='Python',seq=0;
function problem(e){$('error').textContent=e.message;$('error').hidden=false}
async function request(operation,body={}){
 const resp=await fetch('/api/developer',{method:'POST',headers:{'X-Workspace':'local'},body:JSON.stringify({...body,operation})});
 const value=await resp.json();if(!resp.ok)throw Error(value.error);return value
}
function download(name,x){
 const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([pretty(x)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)
}
function invalid(){
 seq++;data=null;$('snippets').hidden=true;$('correct').hidden=true;$('result').textContent='内容已修改，请重新核验。';$('diff').textContent='';$('error').hidden=true
}
function load(x){
 invalid();const {source,...policy}=x.policy;
 $('task').value=x.task;$('src').value=typeof source==='string'?source:Array.isArray(source)?pretty(source):source.text;
 $('policy').value=pretty(policy);$('draft').value=pretty(x.draft);$('final').value=pretty(x.final)
}
function compare(){
 const a=JSON.parse($('draft').value),b=JSON.parse($('final').value);
 if(!Array.isArray(a)||!Array.isArray(b))return '未提供两份记录数组';
 const parts=[];
 for(let i=0;i<Math.max(a.length,b.length);i++){
  for(const k of new Set([...Object.keys(a[i]||{}),...Object.keys(b[i]||{})])){
   if(a[i]?.[k]!==b[i]?.[k])parts.push('#'+(i+1)+' '+k+'   '+(a[i]?.[k]??'∅')+' → '+(b[i]?.[k]??'∅'))
  }
 }
 return parts.join('\n')||'两份输入相同'
}
async function run(){
 invalid();const token=seq;
 try{
  const raw=$('src').value;
  const input={task:$('task').value,policy:{...JSON.parse($('policy').value),source:raw.trimStart().startsWith('[')?JSON.parse(raw):raw},draft:JSON.parse($('draft').value),final:JSON.parse($('final').value)};
  const x=await request('replay',input);if(seq!==token)return;data=x;
  local.unshift(x);if(local.length>30)local.pop();
  const r=x.decision,rows=r.audit?.rows||[],ids=new Set(rows.flatMap(item=>item.evidence_rows||[]));
  $('result').innerHTML=`<div class="badge ${r.allowed?'ok':''}">${r.allowed?'允许交付':'阻止交付'} · ${esc(r.code)}</div>
   <p>${esc(r.reason)}</p><small>运行 ${esc(x.run_id)} · ${x.steps.at(-1).elapsed_ms} ms</small>
   ${x.steps.map((s,i)=>`<button data-phase="${i}">${s.name==='draft'?'草稿核验':'最终复核'} · ${esc(s.code)}</button>`).join('')}
   <pre id="step" hidden></pre>
   ${rows.slice(0,10).map(item=>`<p>#${item.index+1}　${esc(item.code)}　${item.source===null?'无原行':'R'+(item.source+1)} ${item.suggestion==null||item.status==='COMPLETE'?'':'→ 建议 R'+(item.suggestion+1)}</p>`).join('')}
   ${[...ids].slice(0,8).map(i=>`<pre>R${i+1}　${esc((r.audit.evidence[i]||[]).map(c=>r.audit.source.columns[c.col]+'='+c.raw).join(' · '))}</pre>`).join('')}
   <details><summary>完整依据与行定位</summary><pre>${esc(pretty(r))}</pre></details>`;
  $('snippets').hidden=false;$('correct').hidden=!rows.some(item=>item.status!=='COMPLETE'&&item.suggestion!=null);
  $('diff').textContent=compare();snippets()
 }catch(e){problem(e)}
}
$('result').onclick=e=>{if(e.target.dataset.phase!==undefined){$('step').hidden=false;$('step').textContent=pretty(data.steps[+e.target.dataset.phase])}};
$('correct').onclick=()=>{
 const next=clone(data.final);
 for(const r of data.decision.audit.rows)if(r.suggestion!=null&&r.status!=='COMPLETE')next[r.index][data.policy.citation||'ref']='R'+(r.suggestion+1);
 $('final').value=pretty(next);run()
};
function snippets(){
 const p=JSON.stringify(JSON.stringify(data.policy)),r=JSON.stringify(JSON.stringify({records:data.final})),want=JSON.stringify(data.decision.code);
 const prefix=`import json
from omniagent.bridge import Bridge
policy = json.loads(${p})
request = json.loads(${r})
`;
 const code={
 Python:prefix+`decision = Bridge(policy).dispatch("verify_report", request)
print(decision["code"])
assert decision["code"] == ${want}`,
 MCP:`oa-mcp --config policy.json\n\n`+pretty({name:'verify_report',arguments:{request:{records:data.final}}}),
 REST:`oa-rest --config policy.json --port 8787\n\ncurl -H "Content-Type: application/json" --data-binary @request.json http://127.0.0.1:8787/v1/verify/report`,
 LangGraph:prefix+`from tempfile import TemporaryDirectory
from pathlib import Path
from omniagent.integrations import make_gate
with TemporaryDirectory() as d:
    graph = make_gate(Bridge(policy).verifier, str(Path(d)/"ledger.db"), "repro")
    result = graph.invoke({"text": json.dumps(request["records"])})
    print(result["code"])
    assert result["code"] == ${want}`,
 CLI:'oa-check call verify_report --config policy.json --request request.json'
 };
 $('tabs').innerHTML=Object.keys(code).map(k=>`<button class="${tab===k?'current':''}">${k}</button>`).join('');
 $('code').textContent=code[tab];
 $('note').textContent=['Python','LangGraph'].includes(tab)?'代码包含当前来源与候选。请在已安装相应依赖的环境运行。':'请下载 policy.json 和 request.json。MCP 下方是工具参数，REST 需在另一终端调用。'
}
$('tabs').onclick=e=>{if(e.target.tagName==='BUTTON'){tab=e.target.textContent;snippets()}};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('code').textContent);$('note').textContent='已复制，请注意代码含来源与任务内容。'}catch{const s=getSelection();s.selectAllChildren($('code'));$('note').textContent='已选中，请手动复制'}};
$('save').onclick=()=>download('repro.json',data);
$('config').onclick=()=>download('policy.json',data.policy);
$('request').onclick=()=>download('request.json',{records:data.final});
$('compare').onclick=()=>{try{$('diff').textContent=compare()}catch(e){problem(e)}};
for(const k of ['task','src','policy','draft','final'])$(k).oninput=invalid;
$('start').onclick=run;$('sample').onclick=()=>{load(initial);run()};
function traces(){
 const all=[...local,...fixtures],field=$('filter'),old=field.value;
 field.replaceChildren(new Option('全部判定',''),...[...new Set(all.map(x=>x.decision.code))].map(c=>new Option(c,c)));
 field.value=old||'';
 const rows=all.filter(x=>x.task.toLowerCase().includes($('search').value.toLowerCase())&&(!field.value||field.value===x.decision.code));
 $('count').textContent=rows.length+' 条 · '+local.length+' 次本页执行 · 48 份构造轨迹';
 $('list').replaceChildren(...rows.map(x=>{const b=document.createElement('button');b.textContent=x.task+' · '+x.decision.code;b.onclick=()=>choose(x,b);return b}));
 function choose(x,b){
  active=x;for(const it of $('list').children)it.classList.toggle('current',it===b);
  $('replay').disabled=!x;$('picked').textContent=x?.task||'暂无匹配项';$('summary').textContent=x?(x.run_id?'本页核验 · '+x.run_id:'构造轨迹 · 回放时重新核验'):'';
  $('details').textContent=x?pretty(x):''
 }
 choose(rows[0],$('list').firstChild)
}
$('search').oninput=traces;$('filter').onchange=traces;$('wipe').onclick=()=>{local=[];traces()};
$('replay').onclick=()=>{load(active);location.hash='play';run()};
$('restore').onclick=()=>$('load').click();
$('load').onchange=async()=>{
 try{const f=$('load').files[0];if(!f||f.size>6*1024*1024)throw Error('选择不超过 6 MiB 的复现用例。');
 const x=JSON.parse(await f.text());if(!x?.policy?.source||!Array.isArray(x.final))throw Error('用例格式不正确。');
 load(x);location.hash='play';await run()}catch(e){problem(e)}
};
const guides=[
 ['Python SDK · 3.11+','运行最终报告核验','pip install .','python examples/report_gate.py','doctor','核心可用。若导入失败，请确认虚拟环境。','examples/report_gate.py'],
 ['MCP · SDK 1.30','发现工具并校验一正一负两份报告','pip install ".[mcp]"','oa-mcp --config connectors/host-policy.json','mcp','本机 stdio 实测。客户端需绝对路径和独立重启。','connectors/smoke_mcp.py'],
 ['LangGraph · 1.3.3','最终检查、条件路由、本地去重','pip install ".[agents]"','python -m connectors.langgraph_demo','langgraph','真实图，不调用远程模型。依赖缺失时安装 agents。','examples/agent_gate/langgraph_demo.py'],
 ['Agent flow · 0.8','联合文件核验并重查、修正、交付','pip install ".[policy]"','python -m examples.agent_gate.flow_demo --store run.sqlite','flow','受控回调和本地 SQLite。更换文件前检查策略。','examples/agent_gate/flow_demo.py'],
 ['OpenAI Agents · 0.27','在实际 Runner 中挂载输出检查','pip install ".[openai,policy]"','python -m examples.agent_gate.openai_demo','','离线模型适配。核对 guardrail 是否绑定到最终 Agent。','examples/agent_gate/openai_demo.py'],
 ['REST · API 0.6','与其他语言共享宿主约束','pip install .','oa-rest --config connectors/host-policy.json --port 8787','','HTTP 六路由实测。仅回环，端口占用请另选。','connectors/http_client.py'],
 ['GitHub Actions · CI','在 PR 上标注错误引用','使用示例 workflow','README.md:7 · CITATION_KEY_MISMATCH','','示例 PR 预期失败。修改 R2 为 R1 复核。','action.yml'],
 ['Dify · plugin 0.11.1','以工具方式复核完整报告','pip install -r connectors/dify/requirements.txt','python -m connectors.dify.build build/dify','','本地加载通过，未验证托管部署。构建目录必须为空且不存在。','connectors/dify/README.md']
];
$('cards').innerHTML=guides.map(([name,use,install,cmd,op,scope,path])=>`<article><h2>${name}</h2>${use}<pre>${esc(install)}\n${esc(cmd)}</pre><small>${scope}</small><div class="toolbar">${op?`<button data-test="${op}">${op==='mcp'?'测试并列出工具':'运行示例'}</button>`:''}${op==='mcp'?'<button data-test="config">配置与复制</button>':''}<a href="https://github.com/longevitywxz/OmniAgent/blob/main/${path}">完整案例 ↗</a><a href="https://longevitywxz.github.io/OmniAgent/guide.html">使用说明</a></div></article>`).join('');
$('connect').onclick=async e=>{
 const op=e.target.dataset.test;if(!op)return;
 $('probe').textContent='正在本机测试…';$('probe').scrollIntoView({block:'nearest'});
 try{const x=await request(op);$('probe').textContent=pretty(x);
 if(op==='config'){ $('probe').replaceChildren();for(const [name,code] of Object.entries(x)){const b=document.createElement('button');b.textContent='复制 '+name;b.onclick=async()=>{try{await navigator.clipboard.writeText(code);b.textContent='已复制'}catch{b.textContent='请手动复制下方内容'}};$('probe').append(b,document.createTextNode('\n'+code+'\n'))}}
 }catch(err){$('probe').textContent=err.message}
};
function route(){
 const key=['runs','connect'].includes(location.hash.slice(1))?location.hash.slice(1):'play';
 for(const k of ['play','runs','connect'])$(k).hidden=k!==key;
 document.querySelectorAll('header a').forEach(a=>a.classList.toggle('active',a.hash==='#'+key));
 if(key==='runs')traces()
}
window.addEventListener('hashchange',route);route();load(initial);run();
fetch('/traces.jsonl').then(r=>r.text()).then(s=>{
 fixtures=s.trim().split('\n').map(line=>{
 const x=JSON.parse(line),keys=x.keys;
 return {task:x.id,policy:{source:x.source,keys,value:x.family==='ml'?'accuracy':'p95',unit:'unit',expected:x.source.slice(0,2).map(r=>Object.fromEntries(keys.map(k=>[k,r[k]])))},draft:x.draft,final:x.submitted,decision:x.final,prior:x.prior,issues:x.issues}
 });route()
}).catch(problem)
