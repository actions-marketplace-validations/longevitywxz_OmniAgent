/* Developer lab. No raw records, labels, IDs, source hashes or error text in lab exports. */
(() => {
 'use strict';
 const L=(zh,en)=>language==='zh'?zh:en;
 const text={
  title:['草稿通过后，最终输出还可能改错引用','A passing draft can still cite the wrong row in the final output'],
  subtitle:['核对交付前的最后一个版本 · 仅在本机预览，不连接发送渠道','Check the final version locally · No delivery channel is connected'],
  allow:['最终内容符合要求','Final content matches'],block:['最终内容未通过','Final content failed'],
  save:['导出原始用例（含原文）','Export raw case (includes data)'],
  regressionLab:['回归测试','Regression tests'],feedbackLab:['反馈与偏好','Feedback'],
  sessionTitle:['本页核验耗时','Local run timings']
 };
 for(const [key,[zh,en]] of Object.entries(text)){messages.zh[key]=zh;messages.en[key]=en}
 for(const [id,key] of [['regression','regressionLab'],['metrics','metrics'],['feedback','feedbackLab']]){
  const a=document.createElement('a');a.href='#'+id;a.dataset.i18n=key;
  $('console-nav').insertBefore(a,$('language'));
 }
 const state={mode:'block',purpose:'sandbox',version:'',selected:null,outcome:null,busy:false,
  imported:null,model:null,compare:null,drill:null,evalError:false,consent:false,feedbackId:null,confirmed:[]};
 const roles=new Map();
 const choices=(options,selected)=>options.map(([k,label])=>
  '<option value="'+esc(k)+'"'+(k===selected?' selected':'')+'>'+esc(label)+'</option>').join('');
 const modeName=k=>({log:L('仅记录','Log only'),review:L('需复核','Require review'),block:L('阻止交付','Block delivery')})[k];
 const purposeName=k=>({sandbox:L('本机试用','Sandbox'),evaluation:L('评测 · 禁入反馈','Evaluation · isolated'),feedback:L('待确认反馈','Feedback candidate')})[k];
 const hostRoute=()=>!data?L('等待核验','Awaiting check'):state.mode==='log'?L('记录判定，宿主自行决定','Record only. Host decides.'):
  data.decision.allowed?L('符合要求，等待宿主提交','Eligible. Await host submission.'):
  state.mode==='review'?L('转人工复核，暂停提交','Hold for human review'):L('拦截本次提交','Stop this submission');
 function preview(){
  const done=!!data,pass=data?.decision.allowed;
  const checks=[
   [L('运行','Run'),done?L('成功','Completed'):resultState==='staleRun'?L('失败','Failed'):resultState==='checking'?L('核验中','Running'):L('未运行','Pending'),done?'good':''],
   [L('内容','Content'),done?(pass?L('符合要求','Matches'):L('未通过','Failed')):'—',done?(pass?'good':'bad'):''],
   [L('实际发送','Actual delivery'),L('未发送','Not sent'),'']
  ];
  $('releasePreview').innerHTML='<div class="oa-preview"><div class="oa-choices"><span>'+L('宿主处置预览','Host preview')+'</span>'+
   ['log','review','block'].map(k=>'<button data-mode="'+k+'" aria-pressed="'+(k===state.mode)+'">'+modeName(k)+'</button>').join('')+
   '</div><div id="runStates">'+checks.map(([label,val,cls])=>'<span>'+label+' <b class="'+cls+'">'+val+'</b></span>').join('')+
   '</div><div id="hostRoute" aria-live="polite">'+hostRoute()+'</div></div>'+
   '<div class="oa-links"><label>'+L('下次核验用途','Next run purpose')+' <select id="purpose">'+choices(['sandbox','feedback','evaluation'].map(k=>[k,purposeName(k)]),state.purpose)+'</select></label>'+
   (data?'<span>'+L('当前','Current')+' · '+purposeName(data.purpose||'sandbox')+'</span>':'')+
   (done&&!pass?'<button id="makeRegression">'+L('转为脱敏回归测试','Create redacted regression')+'</button>':'')+
   '<a href="#feedback">'+L('确认反馈 →','Confirm feedback →')+'</a><small>'+L('预览独立于下方 Bridge 路由，切换不会发起提交。','Preview is separate from Bridge routes. Switching modes never submits anything.')+'</small></div>';
  $('purpose').disabled=resultState==='checking'&&!done;
  $('purpose').onchange=e=>{state.purpose=e.target.value};
  if($('makeRegression'))$('makeRegression').onclick=()=>{pick(data.decision.code);location.hash='regression'};
 }
 $('releasePreview').onclick=e=>{
  if(e.target.dataset.mode){state.mode=e.target.dataset.mode;preview()}
 };
 // Only an allowlisted decision class and the installed SDK version can enter a template.
 const known=['MATCH','CITATION_KEY_MISMATCH','CITATION_INVALID','CLAIM_VALUE_MISSING','CLAIM_UNIT_MISSING',
  'VALUE_MISMATCH','UNIT_MISMATCH','MISSING_ITEM','DUPLICATE_ITEM','MISSING_FIELD','UNKNOWN_FIELD',
  'OUT_OF_SCOPE','INVALID_RECORD','INVALID_VALUE_TYPE','CLAIM_KEY_MISSING','GROUP_CONFLICT',
  'GROUP_MEASUREMENT_MISSING','INVALID_TABLE_CONTENT'];
 const success={item:'node-x',period:'p-a',reading:'317.125',measure:'step',anchor:'R1'};
 const validVersion=v=>typeof v==='string'&&/^[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:(?:a|b|rc|\.dev|\.post)[0-9]{1,4})?$/.test(v);
 function template(code,version){
  if(!known.includes(code)||!validVersion(version))throw Error('Unsupported');
  const candidate={...success};
  const policy={source:'item,period,reading,measure\nnode-x,p-a,317.125,step\nnode-x,p-b,317.125,step\n',
    keys:['item','period'],value:'reading',unit:'measure',citation:'anchor',expected:[{item:'node-x',period:'p-a'}]};
  let final=[candidate];
  switch(code){
   case 'CITATION_KEY_MISMATCH':candidate.anchor='R2';break;
   case 'CITATION_INVALID':candidate.anchor='';break;
   case 'CLAIM_VALUE_MISSING':candidate.reading='';break;
   case 'CLAIM_UNIT_MISSING':candidate.measure='';break;
   case 'VALUE_MISMATCH':candidate.reading='814.625';break;
   case 'UNIT_MISMATCH':candidate.measure='batch';break;
   case 'MISSING_ITEM':final=[];break;
   case 'DUPLICATE_ITEM':final.push({...success});break;
   case 'MISSING_FIELD':delete candidate.anchor;break;
   case 'UNKNOWN_FIELD':candidate.extra='unused';break;
   case 'OUT_OF_SCOPE':candidate.period='p-b';break;
   case 'INVALID_RECORD':final=['invalid'];break;
   case 'INVALID_VALUE_TYPE':candidate.reading=33;break;
   case 'INVALID_TABLE_CONTENT':candidate.reading='\0';break;
   case 'CLAIM_KEY_MISSING':candidate.item='';break;
   case 'GROUP_CONFLICT':policy.source+='node-x,p-a,941,step\n';break;
   case 'GROUP_MEASUREMENT_MISSING':policy.source+='node-x,p-a,,step\n';break;
  }
  const fixSource=['GROUP_CONFLICT','GROUP_MEASUREMENT_MISSING'].includes(code);
  const expected={code,allowed:code==='MATCH'};
  return {kind:'omniagent-regression/v1',synthetic:true,version,task:'synthetic-check',policy,
   draft:[{...success}],final,expectedDraft:fixSource?expected:{code:'MATCH',allowed:true},expected,
   positive:{source:policy.source.split('\n').slice(0,3).join('\n')+'\n',final:[{...success}],expected:{code:'MATCH',allowed:true}}};
 }
 function stage(code){
  if(code==='MATCH')return L('通过','Pass');
  if(/CITATION|GROUP_|KEY_NOT_FOUND/.test(code))return L('取数与来源','Retrieval and source');
  if(/VALUE_MISMATCH|UNIT_MISMATCH/.test(code))return L('数值或单位，需另查计算过程','Value or unit. Inspect calculations separately.');
  if(/MISSING_ITEM|DUPLICATE|OUT_OF_SCOPE/.test(code))return L('输出覆盖','Output coverage');
  return L('解析与字段','Parsing and fields');
 }
 const canBuild=()=>state.selected&&known.includes(state.selected.code)&&validVersion(state.selected.version);
 function pick(code,version=state.version){
  state.selected={code,version};state.outcome=null;
 }
 const bundle=()=>template(state.selected.code,state.selected.version);
 function diagnostics(test){
  const code=test.expected.code;
  const before=test.expectedDraft.allowed;
  const parse=['INVALID_RECORD','INVALID_VALUE_TYPE','MISSING_FIELD','UNKNOWN_FIELD','INVALID_TABLE_CONTENT'].includes(code);
  const lookup=/^CITATION|^GROUP_/.test(code);
  const items=[
   [L('解析与字段','Parsing'),parse?L('结构不合规','Invalid structure'):L('结构可读','Readable structure')],
   [L('取数与定位','Retrieval'),lookup?L('检查引用或来源冲突','Inspect reference or source conflict'):L('没有独立取数轨迹','No retrieval trace')],
   [L('计算','Arithmetic'),code==='VALUE_MISMATCH'?L('数值不符，公式待查','Value differs. Check formula.'):L('未执行公式','No formula executed')],
   [L('最后输出','Final output'),before&&!test.expected.allowed?L('草稿通过后终稿改坏','Draft passed, final failed'):L('核对两次判定','Check both decisions')]
  ];
  return '<details class="diagnostics"><summary>'+L('替代用例定位 · 解析、取数、计算与输出','Fixture diagnosis · parsing, retrieval, arithmetic and output')+'</summary>'+
   items.map(([head,value])=>'<p><b>'+head+'</b> · '+value+'</p>').join('')+'</details>';
 }
 function portable(test){
  return '# Synthetic fixture only. Run with Python 3.11+ and omniagent-evidence installed.\n'+
   'import json, omniagent\nfrom omniagent import Table, EvidenceVerifier\n'+
   'example = json.loads('+JSON.stringify(JSON.stringify(test))+')\n'+
   'print("Recorded SDK", example["version"], "running", omniagent.__version__)\n'+
   'def check(source, records, expected):\n'+
   '    config = dict(example["policy"])\n    config.pop("source")\n'+
   '    verifier = EvidenceVerifier(Table(source.encode(), "synthetic.csv"), **config)\n'+
   '    actual = verifier.verify(records)\n'+
   '    for key, value in expected.items():\n'+
   '        if actual[key] != value:\n            raise AssertionError((key, value, actual[key]))\n'+
   '    print(actual["code"])\n'+
   'check(example["policy"]["source"], example["draft"], example["expectedDraft"])\n'+
   'check(example["policy"]["source"], example["final"], example["expected"])\n'+
   'control = example["positive"]\ncheck(control["source"], control["final"], control["expected"])\n';
 }
 function match(actual,expected){return actual?.code===expected.code&&actual.allowed===expected.allowed}
 async function assertCase(test){
  const {task,policy,draft,final,positive}=test;
  const check=await request('replay',{task,policy,draft,final});
  const control=await request('replay',{task,policy:{...policy,source:positive.source},draft:null,final:positive.final});
  const steps=[check.steps[0],check.decision,control.decision];
  return steps.map((s,i)=>({code:known.includes(s.code)?s.code:'OTHER',pass:match(s,[test.expectedDraft,test.expected,positive.expected][i])}));
 }
 function regression(){
  const failures=local.filter(r=>!r.decision.allowed);
  if(!state.selected&&state.outcome!=='invalid'&&failures.length)pick(failures[0].decision.code);
  const test=canBuild()?bundle():null;
  const label=state.selected?.code||'—';
  const current=state.outcome;
  $('regression').innerHTML='<article class="lab-card"><h2>'+L('把失败变成可重放的断言','Reproduce a failure as executable assertions')+'</h2>'+
   '<p>'+L('仅使用判定类别和 SDK 版本，重新构造最小源表。不会复制原始任务、字段、数值、引用、标识或哈希。这里复现同类故障，无法保留复杂原稿的全部条件。','Only the decision category and SDK version select a synthetic fixture. No original fields, IDs, values, references or hashes are copied. This tests a failure class, not all conditions in a complex report.')+'</p>'+
   '<div class="toolbar"><label>'+L('本页失败','Session failures')+'<select id="failureChoice"><option value="">'+L('选择一次失败','Choose a failure')+'</option>'+
   failures.map((r,i)=>'<option value="'+i+'">#'+(i+1)+' · '+esc(r.decision.code)+'</option>').join('')+'</select></label>'+
   '<button id="exampleRegression">'+L('错引样本','Reference example')+'</button><button id="restoreRegression">'+L('导入脱敏 JSON','Import redacted JSON')+'</button><input hidden id="regFile" type="file" accept=".json"></div>'+
   '<p class="lab-meta">'+esc(label)+' · '+esc(stage(label))+' · SDK '+esc(state.selected?.version||'—')+' → '+esc(state.version||'—')+'</p>'+
   (test?'<div class="lab-pair"><div><strong>'+L('替代源表','Synthetic source')+'</strong><pre>'+esc(test.policy.source)+'</pre></div><div><strong>'+L('模拟最终提交','Synthetic final')+'</strong><pre>'+esc(pretty(test.final))+'</pre></div></div>'+
   '<div class="lab-steps">'+[test.expectedDraft,test.expected,test.positive.expected].map((expected,i)=>'<div><small>'+[L('草稿','Draft'),L('终稿','Final'),L('正向对照','Positive control')][i]+'</small><br><code>'+expected.code+'</code><br>'+
     (Array.isArray(current)?'<b class="'+(current[i].pass?'good':'bad')+'">'+(current[i].pass?'✓ ':'× ')+esc(current[i].code)+'</b>':'')+'</div>').join('')+'</div>'+
   diagnostics(test)+'<div class="toolbar"><button class="go" id="runAssertions">'+L('重放三个断言','Run three assertions')+'</button><button id="saveRegression">JSON ↓</button><button id="savePython">'+L('可运行测试 .py ↓','Python test .py ↓')+'</button></div>':
   '<p>'+L('请先运行失败样本。无模板或取不到版本时不会导出原始输入。','Run a failed case first. Missing templates or versions never fall back to raw input.')+'</p>')+
   '<div id="assertStatus" role="status"></div><small>'+L('数值不符只定位到数值核对环节。本页没有上游计算日志，无法确认公式错误。','A value mismatch identifies a failed comparison. No upstream calculation log is available to diagnose a formula.')+'</small></article>';
  $('assertStatus').textContent=state.busy?L('正在重放…','Replaying…'):current==='invalid'?L('导入被拒绝。请使用未修改的脱敏测试包。','Rejected. Use an unchanged synthetic test bundle.'):
   current==='error'?L('重放失败，未生成通过结果。','Replay failed. No pass recorded.'):Array.isArray(current)?(current.every(x=>x.pass)?L('三个断言均通过','All three assertions passed'):L('断言未通过，请逐步核对。','Assertion failed. Inspect each step.')):'';
  $('failureChoice').onchange=e=>{if(e.target.value!==''){pick(failures[+e.target.value].decision.code);regression()}};
  $('exampleRegression').onclick=()=>{pick('CITATION_KEY_MISMATCH');regression()};
  $('restoreRegression').onclick=()=>$('regFile').click();
  $('regFile').onchange=async e=>{
   try{
    const f=e.target.files[0];if(!f||f.size>16384)throw Error();
    const x=JSON.parse(await f.text()),built=template(x.expected.code,x.version);
    if(JSON.stringify(x)!==JSON.stringify(built))throw Error();
    pick(built.expected.code,built.version);
   }catch{state.selected=null;state.outcome='invalid'}
   regression();
  };
  if(test){
   $('runAssertions').onclick=async()=>{
    const selected=state.selected;
    state.busy=true;state.outcome=null;regression();
    try{const result=await assertCase(test);if(selected===state.selected)state.outcome=result}
    catch{if(selected===state.selected)state.outcome='error'}
    finally{state.busy=false;regression()}
   };
   $('saveRegression').onclick=()=>download('synthetic-regression.json',test);
   $('savePython').onclick=()=>{
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([portable(test)],{type:'text/plain'}));
    a.download='test_synthetic_omniagent.py';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
   };
  }
  $('regression').querySelectorAll('button,select').forEach(el=>el.disabled=state.busy);
 }

 // Imported evaluation rows remain in this closure. They never enter the replay or feedback stores.
 const fields=['model','version','id','family','scope','expected','actual','code','calls','cost_usd','human_minutes'];
 const sample={kind:'evaluation',rows:[]};
 for(const [model,version,codes] of [
  ['Orchid','1.0',['MATCH','MATCH','UNIT_MISMATCH','MATCH']],
  ['Orchid','1.1',['MATCH','CITATION_KEY_MISMATCH','MATCH','MATCH']],
  ['Quartz','2.0',['VALUE_MISMATCH','CITATION_KEY_MISMATCH','MATCH','RUN_ERROR']]]){
  codes.forEach((code,i)=>sample.rows.push({model,version,id:'ex-'+(i+1),family:i<2?'versions':'reports',
   scope:i<2?'reference':'amount',expected:[true,false,true,true][i],
   actual:code==='RUN_ERROR'?null:code==='MATCH',code,calls:1+i%2,cost_usd:(i+1)*.01,
   human_minutes:code==='RUN_ERROR'?null:i%2}));
 }
 const exact=(o,keys)=>o&&typeof o==='object'&&!Array.isArray(o)&&
  Object.keys(o).length===keys.length&&keys.every(k=>Object.hasOwn(o,k));
 const groupId=row=>JSON.stringify([row.model,row.version]);
 const scoreName=row=>row.model+' · '+row.version;
 const passed=r=>r.actual===r.expected;
 function validateEvaluation(file){
  if(!exact(file,['kind','rows'])||file.kind!=='evaluation'||!Array.isArray(file.rows)||
     file.rows.length<1||file.rows.length>5000)throw Error();
  const keys=new Set(),labels=new Map(),systems=new Set();
  for(const r of file.rows){
   if(!exact(r,fields)||['id','model','family','version','scope'].some(k=>
    typeof r[k]!=='string'||!r[k].trim()||r[k]!==r[k].trim()||r[k].length>100||/[\u0000-\u001f]/.test(r[k]))||
    typeof r.expected!=='boolean'||![true,false,null].includes(r.actual)||
    typeof r.code!=='string'||!/^[A-Z][A-Z0-9_]{0,59}$/.test(r.code)||
    (r.code==='MATCH')!==(r.actual===true)||(r.code==='RUN_ERROR')!==(r.actual===null)||
    !Number.isSafeInteger(r.calls)||r.calls<0||r.calls>1e7||
    [r.cost_usd,r.human_minutes].some(x=>x!==null&&(!Number.isFinite(x)||x<0||x>1e9)))throw Error();
   const key=JSON.stringify([groupId(r),r.id]),label=JSON.stringify([r.family,r.scope,r.expected]);
   if(keys.has(key)||(labels.has(r.id)&&labels.get(r.id)!==label))throw Error();
   keys.add(key);labels.set(r.id,label);systems.add(groupId(r));
  }
  if(systems.size>100)throw Error();
  return file;
 }
 const fmt=x=>Number(x.toFixed(6)).toString();
 const sum=(rows,key)=>rows.some(r=>r[key]==null)?L('未完整记录','Incomplete'):fmt(rows.reduce((a,b)=>a+b[key],0));
 const decisionName=x=>x===null?L('运行失败','Run error'):x?L('允许','Allow'):L('拦截','Block');
 const reason=r=>r.actual===null?L('运行失败','Run error'):r.actual?L('误放','False acceptance'):L('误拒','False rejection');
 function evalSummary(rows){
  const items=[
   [L('匹配预期','As expected'),rows.filter(passed).length+' / '+rows.length],
   [L('来源家族','Families'),new Set(rows.map(r=>r.family)).size],
   [L('误放 / 误拒 / 运行失败','False accept / reject / run error'),[true,false,null].map(a=>rows.filter(r=>!passed(r)&&r.actual===a).length).join(' / ')],
   [L('调用次数','Calls'),sum(rows,'calls')],
   [L('成本 · USD','Cost · USD'),sum(rows,'cost_usd')],
   [L('人工分钟','Human minutes'),sum(rows,'human_minutes')]
  ];
  return '<div class="eval-counts">'+items.map(([label,val])=>'<div><small>'+label+'</small><strong>'+val+'</strong></div>').join('')+
   '</div><p>'+L('判定范围','Scope')+' · '+esc([...new Set(rows.map(r=>r.scope))].join(' / '))+'</p>';
 }
 function evaluation(){
  const grouped=new Map();
  for(const r of (state.imported||sample).rows){
   const k=groupId(r);if(!grouped.has(k))grouped.set(k,[]);grouped.get(k).push(r);
  }
  const systems=[...grouped].map(([k,rows])=>[k,scoreName(rows[0])]);
  if(!grouped.has(state.model))state.model=systems[0][0];
  if(!grouped.has(state.compare))state.compare=(systems[1]||systems[0])[0];
  const base=grouped.get(state.model),other=grouped.get(state.compare),idx=new Map(base.map(r=>[r.id,r]));
  const common=other.filter(r=>idx.has(r.id)),correctBefore=common.filter(r=>passed(idx.get(r.id))).length;
  const fixed=common.filter(r=>passed(r)&&!passed(idx.get(r.id))),worse=common.filter(r=>!passed(r)&&passed(idx.get(r.id)));
  const failures=other.filter(r=>!passed(r));
  const detail=failures.find(r=>r.id===state.drill)||failures[0];
  const card=(rows,key,label)=>'<article><label>'+label+' <select id="'+key+'">'+choices(systems,state[key])+'</select></label>'+evalSummary(rows)+'</article>';
  $('evalLab').innerHTML='<article class="lab-card"><div class="toolbar"><h2>'+L('模型与版本对比','Compare systems and versions')+'</h2>'+
   '<span class="tier">'+(state.imported?L('本地导入','Local import'):L('构造样例 · 非实测','Illustration · synthetic'))+'</span>'+
   '<button id="evalImport">'+L('导入评测 JSON','Import evaluation JSON')+'</button><input type="file" id="evalFile" hidden accept=".json">'+
   '<button id="evalTemplate">'+L('下载样例','Download sample')+'</button><button id="evalReset">'+L('恢复样例','Reset sample')+'</button></div>'+
   '<p>'+L('比较宿主预期与实际判定，允许和拒绝都可能正确。只对相同 ID 的同题样本计算变化。仅在本页查看，不参与反馈或公开排名。','Compare host expectations with decisions. Either allowing or blocking can be correct. Deltas use shared IDs only. No feedback use or public ranking.')+'</p>'+
   '<details><summary>'+L('文件格式与限制','File format and limits')+'</summary><p>'+
   L('仅接收 evaluation 类型，最多 5,000 行、100 个系统、2 MiB。每行必须与样例同字段，id 是跨版本稳定题号。actual 为 null 时 code 为 RUN_ERROR。未测费用和分钟用 null，缺一项则总数显示未完整记录。','Evaluation only. Up to 5,000 rows, 100 systems and 2 MiB. Include exactly the sample fields. Use a stable ID across versions. For null actual use RUN_ERROR. Unknown costs and minutes use null and suppress totals.')+'</p><pre>'+esc(pretty({kind:'evaluation',rows:[sample.rows[0]]}))+'</pre></details>'+
   '<div id="evalError" class="bad" role="alert">'+(state.evalError?L('已拒绝导入，当前数据未替换。请检查用途、字段、重复题号与跨版本预期。','Import rejected. Current data unchanged. Check purpose, fields, duplicate IDs and cross-version labels.'):'')+'</div></article>'+
   '<div class="lab-pair">'+card(base,'model',L('基准','Baseline'))+card(other,'compareSystem',L('待比较','Candidate'))+'</div>'+
   '<article class="lab-card"><h2>'+L('同题变化','Matched samples')+'</h2><p id="pairedStats">'+
   (common.length?L('共同题数 ','Shared ')+common.length+' · '+L('符合预期 ','As expected ')+correctBefore+' → '+common.filter(passed).length+' · '+L('修复 ','Fixed ')+fixed.length+' · '+L('退化 ','Regressions ')+worse.length:L('无共同任务，不能比较变化。','No shared tasks. No paired comparison.'))+'</p>'+
   '<h3>'+L('待比较系统的失败','Candidate failures')+' · '+failures.length+'</h3>'+
   (detail?'<div class="lab-pair"><div id="failureRows">'+failures.map((r,i)=>'<button class="'+(r===detail?'current':'')+'" data-drill="'+i+'">'+esc(r.id)+' · '+reason(r)+'</button>').join('')+
    '</div><div id="failureDetail"><b>'+esc(detail.id)+' · '+reason(detail)+'</b><p>'+esc(detail.family)+' / '+esc(detail.scope)+'</p><p>'+
    L('预期','Expected')+' '+decisionName(detail.expected)+' · '+L('实际','Actual')+' '+decisionName(detail.actual)+' · <code>'+esc(detail.code)+'</code></p><pre>'+
    esc(pretty({baseline:idx.get(detail.id)||null,candidate:detail}))+'</pre></div></div>':L('没有偏离预期的记录。','No decisions differ from expectations.'))+'</article>';
  $('compareSystem').value=state.compare;
  $('model').onchange=e=>{state.model=e.target.value;evaluation()};
  $('compareSystem').onchange=e=>{state.compare=e.target.value;state.drill=null;evaluation()};
  $('failureRows')?.addEventListener('click',e=>{
   if(e.target.dataset.drill===undefined)return;
   const top=$('failureRows').scrollTop;
   state.drill=failures[Number(e.target.dataset.drill)].id;evaluation();
   $('failureRows').scrollTop=top;
   if(innerWidth<750)$('failureDetail').scrollIntoView({block:'center'});
  });
  function replace(value){
   state.imported=value;state.evalError=false;state.model=state.compare=state.drill=null;evaluation();
  }
  $('evalImport').onclick=()=>$('evalFile').click();
  $('evalTemplate').onclick=()=>download('evaluation-example.json',sample);
  $('evalReset').onclick=()=>replace(null);
  $('evalFile').onchange=async e=>{
   try{
    const f=e.target.files[0];if(!f||f.size>2097152)throw Error();
    replace(validateEvaluation(JSON.parse(await f.text())));
   }catch{state.evalError=true;evaluation()}
  };
 }

 function track(x,origin){
  const source=x.decision?.source_sha;
  const requested=origin?.isolated?'evaluation':state.purpose;
  const locked=source&&roles.get(source);
  x.purpose='sandbox';
  if(source&&requested!=='sandbox'){
   if(!locked)roles.set(source,requested);
   x.purpose=roles.get(source);
   if(x.purpose!==requested){x.purpose='sandbox';x.roleConflict=true}
  }
  state.feedbackId=x.run_id;state.consent=false;state.feedbackMessage=null;
 }
 function safeTrace(x){
  if(!x||x.purpose!=='feedback'||!validVersion(state.version)||
     !known.includes(x.decision.code)||roles.get(x.decision.source_sha)!=='feedback')return null;
  const steps=x.steps.map(s=>({stage:s.name==='draft'?'draft':'final',
   code:known.includes(s.code)?s.code:'OTHER',matches:s.allowed===true}));
  return {kind:'confirmed-feedback',version:state.version,steps,matched:x.decision.allowed===true,
   outcome:x.decision.code,route:['review','block','allow'].includes(x.next)?x.next:'other',sent:false};
 }
 function exportConfirmed(kind){
  if(!state.confirmed.length)return;
  const rows=state.confirmed.map(entry=>kind==='preferences'?entry.pair:entry.trace).filter(Boolean);
  if(rows.length)download('redacted-'+kind+'.json',{kind:'feedback',format:kind,synthetic_pairs:true,rows});
 }
 function feedback(){
  const x=local.find(r=>r.run_id===state.feedbackId)||local[0],safe=safeTrace(x);
  const paired=safe&&!safe.matched&&!['GROUP_CONFLICT','GROUP_MEASUREMENT_MISSING'].includes(safe.outcome);
  const fixture=paired?template(safe.outcome,state.version):null;
  const count=state.confirmed.filter(y=>y.pair).length;
  const confirmed=state.confirmed.some(y=>y.id===x?.run_id);
  $('feedback').innerHTML='<article class="lab-card"><h2>'+L('人工确认后再导出','Review before exporting')+'</h2>'+
   '<p>'+L('在 Playground 选择「待确认反馈」后重新核验。评测导入不进入此处。本页按来源快照锁定首次选择的评测或反馈用途，不能互换。关闭后不保留锁定或记录。','Select Feedback candidate in Playground before checking. Evaluation imports stay separate. The first evaluation or feedback purpose for a source snapshot is locked on this page. Records and locks do not persist.')+'</p>'+
   '<a href="#play">'+L('回到 Playground','Go to Playground')+' →</a>'+
   '<div class="toolbar"><label>'+L('本页核验','Page runs')+'<select id="feedbackChoice">'+choices(local.map((r,i)=>[r.run_id,'#'+(i+1)+' · '+purposeName(r.purpose||'sandbox')+' · '+r.decision.code]),x?.run_id)+'</select></label></div>'+
   (!safe?'<p class="warning" id="ineligible">'+(x?.roleConflict?L('同一来源已锁定其他用途，已拒绝混用。','Mixed use refused. The source is locked to a different purpose.'):
    L('试用或评测材料不能收录。缺少版本或脱敏模板时同样拒绝导出。','Sandbox and evaluation materials are ineligible. Missing versions or redaction templates are also refused.'))+'</p>':
    '<div class="lab-pair"><div><h3>'+L('脱敏判定轨迹','Redacted decision trace')+'</h3><pre>'+esc(pretty(safe))+'</pre></div><div>'+
    (fixture?'<h3>'+L('偏好对 · 合成模板','Preference pair · synthetic')+'</h3><pre>'+esc(pretty({chosen:fixture.positive.final,rejected:fixture.final}))+'</pre>'+
      '<p>'+L('确认前会重跑正反示例。该偏好只针对上方替代数据。','Both examples are checked again before confirmation. The preference covers only the synthetic records above.')+'</p>':
      '<p>'+L('成功或证据冲突仅保留判定轨迹，不构造同源偏好对。','Passing runs and conflicting sources contribute a decision trace only.')+'</p>')+
    '</div></div>')+
   '<label class="lab-consent"><input id="reviewConsent" type="checkbox"> '+L('我已核对以上脱敏记录及适用的偏好方向，同意加入本页反馈。','I reviewed the redacted record and any preference direction. Add it to this page’s feedback.')+'</label>'+
   '<div class="toolbar"><button class="go" id="confirmFeedback">'+L('确认收录','Confirm record')+'</button><span role="status" id="feedbackStatus"></span></div></article>'+
   '<article class="lab-card"><h2>'+L('已确认 · 仅本页','Confirmed on this page')+'</h2><p id="feedbackCounts">'+
   L('符合 ','Passing ')+state.confirmed.filter(a=>a.trace.matched).length+' · '+L('失败 ','Failed ')+state.confirmed.filter(a=>!a.trace.matched).length+' · '+L('偏好对 ','Pairs ')+count+'</p>'+
   '<div class="toolbar"><button id="exportTraces">'+L('脱敏轨迹 JSON ↓','Redacted traces JSON ↓')+'</button>'+
   '<button id="exportPairs">'+L('偏好对 JSON ↓','Preference pairs JSON ↓')+'</button>'+
   '<button id="clearFeedback">'+L('清空已确认记录','Clear confirmed records')+'</button></div>'+
   '<small>'+L('不包含原始文本、数据、标签或哈希。导出不会自动触发训练或发送。','No original text, data, labels or hashes. Export never starts training or sends anything.')+'</small></article>';
  $('feedbackStatus').textContent=state.feedbackBusy?L('正在核验…','Checking…'):confirmed?L('已确认','Confirmed'):
   state.feedbackMessage==='failed'?L('示例未重放通过，未收录。','Replay failed. Record not added.'):'';
  $('reviewConsent').disabled=!safe||confirmed||!!state.feedbackBusy;
  $('reviewConsent').checked=!!safe&&!confirmed&&state.consent;
  $('confirmFeedback').disabled=!$('reviewConsent').checked||!!state.feedbackBusy;
  $('feedbackChoice').onchange=e=>{state.feedbackId=e.target.value;state.consent=false;state.feedbackMessage=null;feedback()};
  $('reviewConsent').onchange=e=>{state.consent=e.target.checked;$('confirmFeedback').disabled=!state.consent};
  $('confirmFeedback').onclick=async()=>{
   if(!safe||!state.consent||state.feedbackBusy||confirmed)return;
   state.feedbackBusy=true;feedback();
   try{
    let pair=null;
    if(fixture){
     const check=await assertCase(fixture);
     if(!check.every(s=>s.pass))throw Error();
     pair={synthetic:true,version:state.version,policy:fixture.policy,chosen:fixture.positive.final,rejected:fixture.final,
      chosenCode:'MATCH',rejectedCode:fixture.expected.code};
    }
    if(!state.consent||state.feedbackId!==x.run_id||!local.includes(x))return;
    state.confirmed.push({id:x.run_id,trace:safe,pair});
   }catch{state.feedbackMessage='failed'}
   finally{state.feedbackBusy=false;state.consent=false;feedback()}
  };
  $('exportTraces').disabled=!state.confirmed.length;
  $('exportPairs').disabled=!count;
  $('exportTraces').onclick=()=>exportConfirmed('traces');
  $('exportPairs').onclick=()=>exportConfirmed('preferences');
  $('clearFeedback').onclick=()=>{state.consent=false;state.confirmed=[];feedback()};
 }
 function refresh(){
  if(!$('metrics').hidden)evaluation();
  if(!$('regression').hidden)regression();
  if(!$('feedback').hidden)feedback();
 }
 window.consoleLab={track,preview,refresh};
 $('wipe').addEventListener('click',()=>{
  state.confirmed=[];state.feedbackId=null;state.consent=false;state.selected=null;
  state.outcome=null;refresh();
 });
 if(data&&!data.purpose){track(data);if(local[0])local[0].purpose=data.purpose}
 applyLanguage(language);
 fetch('/api/ready',{cache:'no-store'}).then(r=>r.json()).then(x=>{
  if(x.ok&&validVersion(x.version)){
   state.version=x.version;
   if(state.selected&&!state.selected.version)state.selected.version=x.version;
   refresh();
  }
 }).catch(()=>{});
})();
