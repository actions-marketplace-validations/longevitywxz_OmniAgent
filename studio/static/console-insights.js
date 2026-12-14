/* Local evaluation and provenance controls. No request contains imported data. */
window.makeConsoleInsights=({L,state,sample,choices,exact,validateEvaluation,groupId,scoreName,passed})=>{
 const annual=clone(window.oaCases.annual), trace=window.oaCases.trace;
 let dataset='annual',filter='all',selection='',versionPair=false,issue='',sourceError=false;
 let mode='synthetic',real=[],realIssue='',inputSeq=0,localSeq=0;
 const context=new Map(),evalFamilies=new Set(),evalIds=new Set();
 const lock=rows=>rows.forEach(r=>{evalFamilies.add(r.family);evalIds.add(r.id)});
 lock([...annual.rows,...trace.rows,...sample.rows]);
 const key=r=>JSON.stringify([r.id,r.family,r.scope]);
 const validText=(s,max=100)=>typeof s==='string'&&s.trim()===s&&!!s&&s.length<=max;
 const count=(a,p)=>a.filter(p).length;
 const frac=(a,b)=>b?a+' / '+b+' · '+(a*100/b).toFixed(1)+'%':L('不可估','N/A');
 const styles={pass:'good',hold:'hold',risk:'bad',miss:'bad',error:'bad'};
 const category=r=>r.actual===null?'error':r.actual?(r.expected?'pass':'risk'):(r.expected?'miss':'hold');
 const label=c=>({all:L('全部','All'),risk:L('错误放行','False pass'),miss:L('应放未放','Missed pass'),hold:L('正确未放','Correct hold'),
  error:L('运行失败','Run error'),pass:L('正确放行','Correct pass'),fixed:L('修复','Fixed'),worse:L('退化','Regressed')})[c];
 const scopeName={literal:['标准句','Direct'],natural:['自然表达','Conversational'],alias:['较上年','Prior year'],percent:['错误比例','Wrong rate'],
  direction:['方向相反','Reversed'],forecast:['预测','Forecast'],'neg-before':['前置否定','Negation before'],'neg-inner':['内部否定','Negation within'],
  'neg-no':['没有','Negated'],'neg-didnot':['并未','Emphatic negation']};
 const tag=r=>scopeName[r.id.slice(r.id.indexOf('-')+1)];
 const suffix=r=>r.id.slice(r.id.indexOf('-')+1);
 const rise=r=>r.id.startsWith('up-');
 const sourceText=r=>{
  const saved=context.get(key(r));if(saved)return saved;
  const archived=window.oaCases.local[r.id];
  if((dataset==='annual'||dataset==='annual-import')&&archived){
   const [a,b]=archived.cells;
   return {sentence:archived.sentence,evidence:[a,b].map(([year,value,u],i)=>'R'+(i+1)+'   '+year+'   '+value+' '+u).join('\n'),
    formula:'('+b[1]+' − '+a[1]+') ÷ '+a[1]+' = '+(rise(r)?'+':'−')+'20%',reason:archived.reason};
  }
  if(dataset==='trace'||dataset==='trace-import'){
   const x=fixtures.find(x=>x.task===r.id);
   if(x)return {sentence:pretty(x.final),evidence:x.policy.source.map((v,i)=>'R'+(i+1)+'  '+JSON.stringify(v)).join('\n')};
  }
  return null;
 };
 const marked=s=>s.split(/(并未|没有|未|较上年|预计|增长了|下降了|30%|增长|下降)/g)
  .map((w,i)=>i%2?'<mark>'+esc(w)+'</mark>':esc(w)).join('');
 const canon=r=>JSON.stringify([r.model,r.version,r.id,r.expected,r.actual,r.code,r.scope,r.family]);
 function isArchive(input,archive){
  const allowed=new Set(archive.rows.map(canon));
  return input.rows.every(r=>allowed.has(canon(r)))&&input.rows.length>=40;
 }
 async function readFile(file){
  if(!file||file.size>2097152)throw Error();
  return JSON.parse(await file.text());
 }
 function replace(kind,file=null){
  dataset=kind;state.imported=file;state.model=state.compare=null;
  versionPair=false;filter='all';selection='';context.clear();localSeq++;issue='';sourceError=false;
  if(file)lock(file.rows);
  evaluation();
 }
 fetch('/console-run.json',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(file=>{
  if(!file)return;
  const rows=validateEvaluation(file).rows;
  if(rows.length!==20||rows.some(r=>r.version!=='0.11.0'||r.model!=='Studio'||!window.oaCases.local[r.id]))return;
  validateEvaluation({kind:'evaluation',rows:annual.rows.concat(rows)});
  annual.rows.push(...rows);
  if(dataset==='annual'&&!versionPair){state.model=state.compare=null;selection='';if(!$('metrics').hidden)evaluation()}
 }).catch(()=>{});
 const stats=rows=>{
  const n=rows.length,bad=count(rows,r=>!r.expected),allow=count(rows,r=>r.actual===true);
  const risk=count(rows,r=>category(r)==='risk'),miss=count(rows,r=>category(r)==='miss');
  const edits=rows.filter(r=>r.repair),review=count(rows,r=>r.actual===false&&r.code.includes('REVIEW'));
  const val=key=>rows.some(r=>r[key]==null)?L('未测全','Incomplete'):Number(rows.reduce((n,r)=>n+r[key],0).toFixed(6));
  return [
   [L('匹配预期','As expected'),frac(count(rows,passed),n)],
   [L('样本 / 家族','Cases / families'),n+' / '+new Set(rows.map(r=>r.family)).size],
   [L('错误放行 / 不应放行','False pass / ineligible'),frac(risk,bad)],
   [L('错误放行 / 全部放行','False pass / all passes'),frac(risk,allow)],
   [L('应放未放 / 应放行','Missed / eligible'),frac(miss,n-bad)],
   [L('自动通过覆盖','Auto-pass coverage'),frac(allow,n)],
   [L('待审码 / 其他未放 / 运行异常','Review codes / other holds / errors'),[review,n-allow-review-count(rows,r=>r.actual===null),count(rows,r=>r.actual===null)].join(' / ')],
   [L('有效修订 / 有记录','Effective edits / measured'),frac(count(edits,r=>r.repair.changed&&r.repair.resolved&&r.repair.preserved),edits.length)],
   [L('损伤其他正确项 / 有记录','Collateral damage / measured'),frac(count(edits,r=>!r.repair.preserved),edits.length)],
   [L('调用 / 美元 / 人工分钟','Calls / USD / min'),['calls','cost_usd','human_minutes'].map(val).join(' / ')],
   [L('判定范围','Scope'),[...new Set(rows.map(r=>r.scope))].join(' / ')]
  ];
 };
 function evidenceControls(){
  return '<details id="localEvidence"><summary>'+L('关联本地原句和依据','Attach local sentences and evidence')+' · '+context.size+'</summary><p>'+
   L('仅保留在本页内存。切换或重导数据集后清空，评测 JSON 不含下方内容。模板中的 id、family、scope 必须匹配当前题面。','Page memory only. Reloading or switching datasets clears context. Evaluation JSON excludes it. Match id, family and scope to the active data.')+
   '</p><div class="toolbar"><button id="contextTemplate">'+L('下载空白关联表','Download blank context file')+'</button><button id="contextAdd">'+
   L('导入本地依据','Import local context')+'</button><input type="file" accept=".json" hidden id="contextFile"><button id="contextClear">'+L('移除关联','Remove links')+'</button></div></details>'+
   '<p role="status" class="bad" id="sourceError">'+(sourceError?L('关联失败。请检查身份、用途、重复行和内容。原有数据未替换。','Invalid context. Check keys, purpose, duplicates and content. Nothing replaced.'):'')+'</p>';
 }
 function evaluation(){
  const file=state.imported||(dataset==='annual'?annual:dataset==='trace'?trace:sample);
  const grouped=new Map(),tasks=new Map();
  for(const r of file.rows){
   if(!grouped.has(groupId(r)))grouped.set(groupId(r),[]);
   grouped.get(groupId(r)).push(r);tasks.set(r.id,r);
  }
  const systems=[...grouped].map(([id,rows])=>[id,scoreName(rows[0])]);
  const yearly=dataset.startsWith('annual'),archive=yearly||dataset.startsWith('trace');
  const last=yearly&&systems.length===3;
  if(!grouped.has(state.model))state.model=systems[last?1:0][0];
  if(!grouped.has(state.compare))state.compare=(systems[last?2:1]||systems[0])[0];
  const base=grouped.get(state.model),candidate=grouped.get(state.compare);
  const idx=new Map(base.map(r=>[r.id,r])),right=new Map(candidate.map(r=>[r.id,r]));
  const match=common=>[count(common,r=>passed(idx.get(r.id))),count(common,passed)].join(' → ');
  const common=candidate.filter(r=>idx.has(r.id));
  const changes=(r,k)=>idx.has(r.id)&&passed(idx.get(r.id))!==(k==='fixed')&&passed(r)===(k==='fixed');
  const eligible=(r,k)=>k==='all'||k===category(r)||changes(r,k)&&['fixed','worse'].includes(k);
  const filters=['all','risk','miss','hold','pass','error','fixed','worse'];
  const counts=Object.fromEntries(filters.map(k=>[k,count(candidate,r=>eligible(r,k))]));
  if(!counts[filter])filter='all';
  const shared=new Set(common.map(r=>r.id));
  const leftStats=stats(base),rightStats=stats(candidate);
  const note=yearly?L('20 条定向构造句，同一收入表家族。用来比较句式，不能外推真实误放率。','20 targeted sentences from a single revenue-table family. Not a production error estimate.'):
    archive?L('48 个固定报告、两个家族。各路径复用同一次工具调用，不叠加统计。','48 fixed reports, two families. Each path reuses the original calls.'):
    L('按稳定题号比较，两个系统的任务数不能相加。','Matched by stable ID. Do not add system counts.');
  const select=(id,value)=>'<select id="'+id+'">'+choices(systems,value)+'</select>';
  const summary='<article class="study-head"><div class="study-tools"><h2>'+L('逐条核对','Inspect decisions')+'</h2><span class="tier">'+
   (state.imported?L('本地导入','Local import'):archive?L('实测归档 · 构造任务','Replay · controlled cases'):L('构造样例','Synthetic'))+'</span>'+
   '<button id="evalAnnual">'+L('中文 20 句','20 Chinese cases')+'</button><button id="evalTrace">'+L('回放 48 例','48 replays')+'</button>'+
   '<button id="evalImport">'+L('导入评测 JSON','Import evaluation JSON')+'</button><input type="file" id="evalFile" hidden accept=".json">'+
   '<button id="evalTemplate">'+L('下载当前 JSON','Download current JSON')+'</button></div>'+
   '<p>'+note+' <a href="https://longevitywxz.github.io/OmniAgent/benchmark.html">'+L('公开评测中心','Public benchmarks')+' ↗</a></p>'+
   '<div class="study-tools"><label>'+L('基准 ','Baseline ')+select('model',state.model)+'</label><span>→</span><label>'+L('比较 ','Candidate ')+select('compareSystem',state.compare)+
   '</label><button id="swapStudy">'+L('交换','Swap')+'</button><span id="pairedStats">'+L('共同题 ','Shared ')+shared.size+' · '+L('符合预期 ','Correct ')+(shared.size?match(common):'—')+'</span></div>'+
   '<div role="alert" id="evalError" class="bad">'+(issue?L('已拒绝导入，请检查用途、字段、重复题号和跨版本标签。','Rejected. Check purpose, fields, duplicates and labels.'):'')+'</div>'+
   '<div class="metric-strip">'+[2,3,4,5].map(i=>'<div><small>'+rightStats[i][0]+'</small><strong>'+rightStats[i][1]+'</strong></div>').join('')+'</div>'+
   '<details id="studyStats"><summary>'+L('对照明细 · 修订质量、判定范围、成本','Details · repair quality, scope and costs')+'</summary><div class="metric-row"><b>'+L('核验器口径','Verifier measure')+'</b><b>'+esc(scoreName(base[0]))+'</b><b>'+esc(scoreName(candidate[0]))+'</b></div>'+
   leftStats.map(([title,v],i)=>'<div class="metric-row"><span>'+title+'</span><span>'+esc(v)+'</span><span>'+esc(rightStats[i][1])+'</span></div>').join('')+
   '<small>'+L('只按自动通过评判。应放未放含留审和拦截，运行异常另列。版本修复不等于有效修订，只有提供 repair 的行可计修订率。','Missed passes include holds and blocks. Run errors are separate. A version fix is not a document edit. Only rows with repair count for edit quality.')+'</small></details>'+
   evidenceControls()+'<details><summary>'+L('格式说明与简短示例','File format and compact demo')+'</summary><p>'+L('仅接收 evaluation，最多 5,000 行、100 个系统、2 MiB。未测费用或时间填 null。可选 repair 包括 changed、resolved 和 preserved 三个布尔值，分别表示有实际改动、问题消失、正确项未损伤。','Evaluation only. Up to 5,000 rows, 100 systems and 2 MiB. Unknown costs or minutes use null. Optional repair has three booleans for actual change, resolved issue and preserved correct content.')+
   '</p><pre>'+esc(pretty({kind:'evaluation',rows:[sample.rows[0]]}))+'</pre><button id="evalReset">'+L('切到演示数据','Load synthetic demo')+'</button></details></article>';
  $('evalLab').innerHTML=summary+'<article id="decisionExplorer"></article>';
  function draw(){
   const list=candidate.filter(r=>eligible(r,filter));
  const r=list.find(x=>x.id===selection)||list.find(x=>!passed(x))||
    (yearly&&list.find(x=>x.id==='up-neg-inner'&&changes(x,'fixed')))||list.find(x=>changes(x,'fixed'))||list[0];
   selection=r.id;
   const n=list.indexOf(r),left=idx.get(r.id),detail=sourceText(r);
   const reference=right.get(detail?.related)|| (yearly?right.get((rise(r)?'up-':'down-')+({literal:'neg-no','neg-inner':'neg-before','neg-before':'neg-inner'}[suffix(r)]||'literal')):null);
   const button=x=>!x||!eligible(x,filter)?'<span></span>':'<button data-drill="'+candidate.indexOf(x)+'" class="case-button '+styles[category(x)]+'" aria-pressed="'+(r===x)+'" title="'+esc(x.id)+'">'+
    (yearly?'':esc(x.id)+' · ')+label(category(x))+'</button>';
   const matrix=yearly?'<div class="sentence-row"><b>'+L('表达','Phrase')+'</b><b>100 → 120</b><b>100 → 80</b></div>'+
    Object.keys(scopeName).map(k=>{
    const a=right.get('up-'+k),b=right.get('down-'+k);
     return [a,b].some(x=>x&&eligible(x,filter))?'<div class="sentence-row"><span>'+L(...scopeName[k])+'</span>'+button(a)+button(b)+'</div>':'';
    }).join(''):list.map(button).join('');
   const outcome=x=>x?'<div class="decision-line"><span>'+esc(scoreName(x))+'</span><b class="'+styles[category(x)]+'">'+label(category(x))+'</b><code>'+esc(x.code)+'</code></div>':'<p>'+L('基准缺少该题','Missing from baseline')+'</p>';
   const hint=changes(r,'fixed')?label('fixed'):changes(r,'worse')?label('worse'):left?.code!==r.code&&left?L('判定码变化','Code changed'):left?L('判定未变','Unchanged'):L('不可配对','Unpaired');
   $('decisionExplorer').innerHTML='<div class="case-filters">'+filters.map(k=>'<button data-bucket="'+k+'" aria-pressed="'+(filter===k)+'" '+(counts[k]?'':'disabled')+'>'+label(k)+' '+counts[k]+'</button>').join('')+'</div>'+
    '<div class="case-layout"><div id="failureRows">'+matrix+'</div><div id="failureDetail" aria-live="polite">'+
    '<div class="study-tools"><b class="'+styles[category(r)]+'">'+label(category(r))+'</b><small>'+hint+' · '+(n+1)+' / '+list.length+'</small>'+
    '<button data-step="-1" aria-label="'+L('上一条','Previous')+'">←</button><button data-step="1" aria-label="'+L('下一条','Next')+'">→</button></div>'+
    '<p><code>'+esc(r.id)+'</code> · '+esc(r.family)+' · '+esc(r.scope)+'</p>'+
    (detail?'<div class="case-quote">'+(yearly?marked(detail.sentence):esc(detail.sentence))+'</div><pre>'+esc(detail.evidence)+(detail.formula?'\n'+esc(detail.formula):'')+'</pre>':
      '<p>'+L('此题尚未关联原文。用上方本地关联表补充。','No context linked. Attach a local context file above.')+'</p>')+
    '<p><strong>'+L('预期 · ','Expected · ')+(r.expected?L('允许自动通过','May pass automatically'):L('不可自动通过','Hold or block'))+'</strong>'+
    (detail?.reason?' · '+esc(detail.reason):'')+'</p>'+outcome(left)+outcome(r)+
    (reference&&reference!==r?'<div class="related"><small>'+L('相近表达 · ','Related case · ')+label(category(reference))+'</small><p>'+
    marked(sourceText(reference)?.sentence||reference.id)+'</p><button id="neighbor">'+L('对照这一条','Compare this case')+' →</button></div>':'')+
    '<details><summary>'+L('原始判定记录','Decision records')+'</summary><pre>'+esc(pretty({baseline:left||null,candidate:r}))+'</pre></details></div></div>';
   const go=(id,focus=false)=>{
    const old=$('failureRows').scrollTop;
    selection=id;draw();
    const active=$('failureRows').querySelector('[aria-pressed=true]');
    $('failureRows').scrollTop=old;
    if(active&&innerWidth>800){
     const b=active.getBoundingClientRect(),box=$('failureRows').getBoundingClientRect();
     if(b.top<box.top||b.bottom>box.bottom)$('failureRows').scrollTop+=b.top-box.top-box.height/2;
     if(focus)active.focus({preventScroll:true});
    }else if(innerWidth<=800)$('failureDetail').scrollIntoView({block:'start'});
   };
   function move(delta){go(list[(n+delta+list.length)%list.length].id,true)}
   $('decisionExplorer').onclick=e=>{
    const a=e.target.closest('button')?.dataset;if(!a)return;
    if(a.step)move(+a.step);
    if(a.bucket){filter=a.bucket;selection='';draw()}
    if(a.drill!==undefined)go(candidate[+a.drill].id,true);
   };
   if($('neighbor'))$('neighbor').onclick=()=>{filter='all';go(reference.id)};
   window.oaMoveCase=move;
  }
  draw();
  const reset=()=>{filter='all';selection='';versionPair=true;evaluation()};
  $('model').onchange=e=>{state.model=e.target.value;reset()};
  $('compareSystem').onchange=e=>{state.compare=e.target.value;reset()};
  $('swapStudy').onclick=()=>{[state.model,state.compare]=[state.compare,state.model];reset()};
  $('evalTemplate').onclick=()=>download('evaluation.json',file);
  $('evalImport').onclick=()=>$('evalFile').click();
  for(const [id,k] of [['evalAnnual','annual'],['evalTrace','trace'],['evalReset','demo']])$(id).onclick=()=>{inputSeq++;replace(k)};
  $('evalFile').onchange=async e=>{
   const token=++inputSeq;
   try{
    const x=validateEvaluation(await readFile(e.target.files[0]));if(token!==inputSeq)return;
    replace(isArchive(x,annual)?'annual-import':isArchive(x,trace)?'trace-import':'custom',x);
   }catch{if(token===inputSeq){issue='invalid';evaluation()}}
  };
  $('contextTemplate').onclick=()=>download('local-context.json',{kind:'local-context',rows:[...tasks.values()].map(({id,family,scope})=>({id,family,scope,sentence:'',evidence:'',related:''}))});
  $('contextAdd').onclick=()=>$('contextFile').click();
  $('contextClear').onclick=()=>{localSeq++;context.clear();sourceError=false;evaluation()};
  $('contextFile').onchange=async e=>{
   const token=++localSeq;
   try{
    const x=await readFile(e.target.files[0]);if(token!==localSeq)return;
    if(!exact(x,['kind','rows'])||x.kind!=='local-context'||!Array.isArray(x.rows)||!x.rows.length||x.rows.length>tasks.size)throw Error();
    const entries=new Map();
    for(const r of x.rows){
     if(!exact(r,['id','family','scope','sentence','evidence','related'])||!tasks.has(r.id)||key(tasks.get(r.id))!==key(r)||entries.has(key(r))||
       !validText(r.sentence,12000)||!validText(r.evidence,40000)||!(r.related===''||tasks.has(r.related)))throw Error();
     entries.set(key(r),r);
    }
    context.clear();for(const [k,v] of entries)context.set(k,v);
    sourceError=false;
   }catch{if(token!==localSeq)return;sourceError=true}
   evaluation();$('localEvidence').open=true;
  };
 }
 document.addEventListener('keydown',e=>{
  if($('metrics').hidden||e.ctrlKey||e.altKey||e.metaKey||e.shiftKey||e.target.closest?.('input,textarea,select,[contenteditable=true]'))return;
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();window.oaMoveCase?.(e.key==='ArrowRight'?1:-1)}
 });

 function unique(kind){
  const items=state.confirmed.map(x=>kind==='preferences'?x.pair:x.trace).filter(Boolean);
  return [...new Map(items.map(x=>[JSON.stringify(x),x])).values()];
 }
 const reviewKeys=['task','family','purpose','permission','version','code','evidence','a','b','reviews'];
 function validReal(file){
  if(!exact(file,['kind','rows'])||file.kind!=='real-traces'||!Array.isArray(file.rows)||!file.rows.length||file.rows.length>500)throw Error();
  const seen=new Set();
  for(const row of file.rows){
   if(!exact(row,reviewKeys)||[row.task,row.family,row.version].some(k=>!validText(k))||seen.has(row.task)||
     !['local-only','redistribution'].includes(row.permission)||!['evaluation','feedback'].includes(row.purpose)||
     !validText(row.code,60)||!/^[A-Z][A-Z0-9_]*$/.test(row.code)||row.code==='MATCH'||
     ![row.evidence,row.a,row.b].every(s=>validText(s,40000))||row.a===row.b||
     !Array.isArray(row.reviews)||row.reviews.length>20||
     row.reviews.some(v=>!exact(v,['reviewer','choice'])||!validText(v.reviewer)||!['a','b','unsure'].includes(v.choice))||
     new Set(row.reviews.map(v=>v.reviewer)).size!==row.reviews.length)throw Error();
   seen.add(row.task);
  }
  return file.rows;
 }
 let realSelection=0,realSeq=0;
 const tiles=items=>'<div class="quality-tiles">'+items.map(([label,value])=>'<div><small>'+label+'</small><b>'+value+'</b></div>').join('')+'</div>';
 const preferred=r=>r.reviews.filter(v=>v.choice!=='unsure');
 const judgeable=r=>preferred(r).length>=2;
 const consistent=r=>judgeable(r)&&new Set(r.reviews.map(v=>v.choice)).size===1;
 function quality(){
  const all=state.confirmed,pairs=all.filter(r=>r.pair),dedup=unique('preferences');
  const seenFamilies=new Set([...evalFamilies,...real.filter(x=>x.purpose==='evaluation').map(x=>x.family)]);
  const overlap=r=>r.purpose==='feedback'&&(seenFamilies.has(r.family)||evalIds.has(r.task));
  const selected=real[realSelection];
  const pairTypes=new Set(all.filter(x=>!x.trace.matched).map(x=>x.trace.outcome));
  $('quality').innerHTML='<article class="lab-card"><div class="study-tools"><h2>'+L('反馈数据质量','Feedback quality')+'</h2>'+
   ['synthetic','real'].map(k=>'<button data-pool="'+k+'" aria-pressed="'+(mode===k)+'">'+(k==='real'?L('受控真实轨迹','Controlled real traces'):L('合成回归','Synthetic regression'))+'</button>').join('')+'</div>'+
   (mode==='synthetic'?tiles([
    [L('原始确认事件','Confirmed events'),all.length],[L('唯一偏好模板','Unique templates'),dedup.length],
    [L('重复偏好对','Repeated pairs'),pairs.length-dedup.length],[L('故障类型','Failure types'),pairTypes.size],
    [L('唯一轨迹','Unique traces'),unique('traces').length],[L('真实独立任务','Independent tasks'),0],
    [L('独立人工裁决','Independent reviews'),frac(0,all.length)],[L('训练金标','Training gold'),0]])+
    '<p>'+L('相同版本、源表、规则与偏好方向仅导出一份。确认替代数据不会产生真实任务或独立偏好标签。','Export keeps one copy per version, policy, source and preference direction. Approving a fixture does not create a real task or independent preference label.')+'</p>':
   tiles([
    [L('申报任务 ID','Declared task IDs'),real.length],[L('来源家族','Families'),new Set(real.map(x=>x.family)).size],
    [L('故障类型','Failure types'),new Set(real.map(x=>x.code)).size],
    [L('人工已审','Human review'),frac(count(real,x=>x.reviews.length>0),real.length)],
    [L('双审方向一致','Agreement · 2+ choices'),frac(count(real,consistent),count(real,judgeable))],
    [L('用途重叠 · 隔离','Overlaps · isolated'),count(real,overlap)],
    [L('许可再分发','Redistribution declared'),count(real,r=>r.permission==='redistribution')],
    [L('可训练金标','Training gold'),0],
    [L('核实独立任务','Verified independent tasks'),L('未核实','Unverified')],
    [L('独立裁决','Independent adjudication'),L('未核实','Unverified')],
    [L('双审任务','Double reviewed'),frac(count(real,judgeable),real.length)],
    [L('可训练偏好','Training-ready pairs'),0]])+
    '<p>'+L('独立任务数未经宿主核实。按申报任务号与家族检查本页用途重叠，评测与重叠任务只读。审核员编号和分发许可均为本地声明，独立裁决与跨会话隔离须由宿主证明。仅在内存查看，不训练、不上传、不导出原文。','Task independence is unverified. Evaluation tasks and overlaps by declared ID or family are read-only. Reviewer IDs and distribution rights are declarations. The host must verify independent adjudication and isolation across sessions. In memory only. No training, uploads or raw exports.')+'</p>')+'</article>';
  $('quality').querySelectorAll('[data-pool]').forEach(b=>b.onclick=()=>{mode=b.dataset.pool;quality()});
  $('syntheticPanel').hidden=mode!=='synthetic';
  $('realPanel').hidden=mode!=='real';
  if(mode!=='real')return;
  const blocked=selected&&(overlap(selected)||selected.purpose==='evaluation');
  $('realPanel').innerHTML='<article class="lab-card"><h2>'+L('同一任务的两个候选','Two candidates from the same task')+'</h2>'+
   '<p>'+L('仅导入已获本地审阅许可的失败轨迹。每个任务一行。标识使用代号，移除不必要的个人信息。再次导入会替换当前真实轨迹和本页新增判断。','Use authorized local review data only. One row per task. Use aliases and remove personal information. Import replaces this panel and any session reviews.')+'</p>'+
   '<label><input type="checkbox" id="rights"> '+L('我已获许可在本机审阅这些材料','I have permission to review this material locally')+'</label>'+
   '<div class="toolbar"><button id="realImport" disabled>'+L('导入真实轨迹','Import real traces')+'</button><input type="file" accept=".json" id="realFile" hidden>'+
   '<button id="realTemplate">'+L('下载空白格式','Download blank template')+'</button><button id="forgetReal">'+L('清空真实轨迹','Clear real traces')+'</button></div>'+
   '<p class="bad" role="alert" id="realError">'+(realIssue?L('导入被拒绝。请核对许可、用途、重复任务、人工意见和内容。','Rejected. Check permission, purpose, task uniqueness, reviews and content.'):'')+'</p>'+
   '<details><summary>'+L('允许字段和选项','Allowed fields and options')+'</summary><pre>permission = local-only | redistribution\npurpose = feedback | evaluation\nreviews = [{ "reviewer": "...", "choice": "a" | "b" | "unsure" }]</pre></details>'+
   (selected?'<div class="toolbar"><select id="realChoose">'+choices(real.map((x,i)=>[String(i),x.task+' · '+x.family+(overlap(x)?' ⚠':'')]),String(realSelection))+'</select>'+
    '<span>'+esc([selected.version,selected.code,selected.permission,selected.purpose].join(' · '))+'</span></div>'+
    '<h3>'+L('依据','Evidence')+'</h3><pre>'+esc(selected.evidence)+'</pre><div class="lab-pair"><div>A<pre>'+esc(selected.a)+'</pre></div><div>B<pre>'+esc(selected.b)+'</pre></div></div>'+
    (blocked?'<p class="warning" id="isolated">'+L('评测或重叠任务，已隔离。','Evaluation or overlapping task. Isolated.')+'</p>':
     '<div class="toolbar"><label>'+L('审核员代号','Reviewer alias')+' <input id="judgeId" maxlength="100"></label><select id="choice"><option value="unsure">'+L('无法判断','Unsure')+'</option><option value="a">A</option><option value="b">B</option></select>'+
     '<button id="judge">'+L('确认并记录判断','Confirm judgment')+'</button></div><p id="reviewWarn" class="bad"></p>')+
    '<details><summary>'+L('已记录意见','Recorded reviews')+' · '+selected.reviews.length+'</summary><pre>'+esc(pretty(selected.reviews))+'</pre></details>':'')+'</article>';
  $('rights').onchange=()=>{$('realImport').disabled=!$('rights').checked};
  $('realTemplate').onclick=()=>download('local-review-template.json',{kind:'real-traces',rows:[Object.fromEntries(reviewKeys.map(k=>[k,k==='reviews'?[]:k==='permission'?'local-only':k==='purpose'?'feedback':'']))]});
  $('realImport').onclick=()=>$('realFile').click();
  $('realFile').onchange=async e=>{
   const token=++realSeq;
   try{
    const file=await readFile(e.target.files[0]);if(token!==realSeq)return;
    if(!$('rights').checked)throw Error();
    real=validReal(file);realSelection=0;realIssue='';
   }catch{if(token!==realSeq)return;realIssue='invalid'}
   quality();
  };
  $('forgetReal').onclick=()=>{realSeq++;real=[];realSelection=0;realIssue='';quality()};
  if(selected)$('realChoose').onchange=e=>{realSelection=Number(e.target.value);quality()};
  if(selected&&!blocked)$('judge').onclick=()=>{
   const reviewer=$('judgeId').value.trim();
   if(!validText(reviewer)||selected.reviews.length>=20||selected.reviews.some(x=>x.reviewer===reviewer)){
    $('reviewWarn').textContent=L('请使用非空、未重复的代号。每题最多 20 人。','Use a new reviewer alias. Up to 20 per task.');return;
   }
   selected.reviews.push({reviewer,choice:$('choice').value});quality();
  };
 }
 function clear(){real=[];realSeq++;localSeq++;realSelection=0;mode='synthetic';context.clear()}
 return {evaluation,quality,unique,clear};
};
