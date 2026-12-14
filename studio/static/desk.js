'use strict';
const $=id=>document.getElementById(id), H=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), raw=JSON.stringify, copy=structuredClone, now=()=>new Date().toISOString(), stamp=x=>new Date(x).toLocaleString();
let en=(localStorage.oaDeskLang||navigator.language).startsWith('en'), T=(a,b)=>en?b:a;
const B=(a,t,c='')=>`<button type="button" data-act="`.concat(a,`" class="`,c,`">`,H(t),'</button>'),opt=(k,v,j)=>`<option value="${H(k)}" ${String(k)===String(j)?'selected':''}>${H(v)}</option>`;
const tag=(label,c='gray')=>`<span class="pill ${c}">${H(label)}</span>`,link=(path,label)=>`<a class="btn" href="${H(path)}">${H(label)}</a>`;
const fmt=s=>H(s).replace(/\n/g,'<br>'),info=(s,cls='gray')=>`<div class="notice ${cls}">${H(s)}</div>`;
const states={RELATION_MISMATCH:['× 计算或方向不符','× Derived claim mismatch','bad'],RELATION_REVIEW:['! 计算待确认','! Check calculation','warn'],MATCH:['✓ 已核验','✓ Verified','good'],MANUAL:['✎ 人工补证','✎ Manual evidence','manual'],SOURCE_CONFLICT:['⇄ 来源冲突','⇄ Source conflict','conflict'],GROUP_CONFLICT:['⇄ 同组冲突','⇄ Conflicting rows','conflict'],VALUE_MISMATCH:['× 数值错误','× Wrong value','bad'],CITATION_KEY_MISMATCH:['× 引用条件错误','× Wrong reference','bad'],CITATION_INVALID:['! 无效引用','! Invalid reference','bad'],UNIT_MISMATCH:['× 单位错误','× Wrong unit','bad'],SUPPORTED:['! 缺少引用','! Citation needed','warn'],SEMANTIC_REVIEW:['! 语义待确认','! Meaning unconfirmed','warn'],KEY_NOT_FOUND:['? 未找到条件','? No matching record','gray'],CLAIM_UNIT_MISSING:['! 缺少单位','! Missing unit','warn'],CLAIM_METRIC_MISSING:['! 缺少指标','! Missing metric','warn'],CLAIM_KEY_MISSING:['! 缺少条件','! Missing key','warn'],NONE:['○ 未覆盖','○ Not checked','gray']};
function state(code){const s=states[code]||['! 待确认','! Review','warn'];return tag(s[+en],s[2])}
function toast(s,bad=false){$('live').textContent=s;$('live').className=bad?'bad':'good';$('live').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('live').hidden=true,5500)}
function run(fn){Promise.resolve().then(fn).catch(e=>toast(e.message,true))}
function dl(blob,name){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)}
function saveJSON(x,name){dl(new Blob([raw(x,null,2)],{type:'application/json'}),name)}
async function api(data,file){
 const res=await fetch(file?'/api/'+data:'/api/desk',{method:'POST',headers:{'X-Workspace':'local','X-Pdf-Name':encodeURIComponent(file?.name||'')},body:file||raw(data)});
 if(!res.ok)throw Error((await res.json()).error);
 if(data?.action==='bundle')return res.blob();
 const out=await res.json();if(out?.entries&&out?.digest)out.engine=deskBuild;return out
}
const db10=new Promise((ok,no)=>{const q=indexedDB.open('oa-studio-desk',1);q.onupgradeneeded=()=>q.result.createObjectStore('projects',{keyPath:'id'});q.onsuccess=()=>ok(q.result);q.onerror=()=>no(q.error)});
async function dbop(op,obj){
 const tx=(await db10).transaction('projects',op==='getAll'?'readonly':'readwrite'),q=tx.objectStore('projects')[op](obj);
 return new Promise((ok,no)=>{tx.oncomplete=()=>ok(q.result);tx.onabort=()=>no(Error(T('本地存储已满或不可用，请下载报告。','Local storage unavailable. Download your report.')))})
}
const fresh=()=>({id:crypto.randomUUID(),name:'',text:'',files:[],primary:0,report:'',mode:'suggest',edits:{},comments:[],versions:[],r:null});
let p=fresh(),all=[],page='home',focus=0,scene=0,changed=false,only=false,filter=false,busy=false,templates=[],undo=[],docRecords=[],gen=0;
const src=()=>p.files[p.primary],files=()=>p.files.map((s,i)=>[i,s]).filter(([,s])=>s.rows?.length);
const display=f=>f.name+(f.sheet?' · '+f.sheet:''), choices=()=>files().map(([i,f])=>opt(i,display(f),p.primary)).join('');
async function persist(){
 p.modified=now();await dbop('put',copy(p));all=[copy(p),...all.filter(x=>x.id!==p.id)]
}
function go(to){drawer=false;if(location.hash==='#'+to)render();else location.hash=to}
function pane(name){if(name!=='check')stopTiming();drawer=false;page=name;render();window.scrollTo(0,0)}
function reset(){stopTiming();affectedOnly=false;openMap=false;guide=0;issueType="";sortRisk=false;drawer=false;p=fresh();focus=0;undo=[];gen++;only=false;filter=false}
function invalidate(){affectedOnly=false;p.proofs=[];p.excludeContext=[];p.impact=null;issueType="";filter=false;p.r=null;p.edits={};undo=[];gen++;focus=0}
function sourcePanel(){
 const f=src();
 return `<button id="drop" class="drop" data-act="pick"><b>＋ ${T('① 原始数据 · 拖入 Excel 或 CSV 选取原表','Drop your table and report or browse')}</b><small>Excel · CSV · TSV · PDF · Word · JSON</small></button>
 ${p.files.length?`<div class="row">${p.files.map((x,i)=>`<span class="file">${H(display(x))} ${B('remove:'+i,'×','quiet')}</span>`).join('')}</div>`:''}
 ${files().length?`<label class="space">${T('核验主表与工作表','Primary source and sheet')}<select id="source">${choices()}</select></label>`:''}
 ${f?.rows?.length?mapping(f):p.files.length?info(T('文档已保留为上下文。请添加结构化原表，或打开论文工作区。','Documents provide context. Add a structured table or open PDF review.'),'warn'):''}`
}
function entry(home=false){
 return `<article><div class="spread"><h2>${T('检查我的报告','Check my report')}</h2>${tag(T('仅本机 · 无需密钥','Local · No API key'),'good')}</div>
 ${sourcePanel()}<div class="spread space"><label for="text">${T('② 待检查报告 · 粘贴或导入 Word','Report · paste or open Word')}</label>${B('word',T('导入报告 DOCX / PDF','Open DOCX / PDF'))}</div>
 <textarea id="text" rows="${home?4:7}" placeholder="${T('在这里粘贴 AI 报告，引用如 [R1]。没有引用也能查找记录。','Paste an AI report here. [R1] is optional for lookup.')}">${H(p.text)}</textarea>
 ${p.report?`<small>${H(p.report)}</small>`:''}<div class="spread space"><select id="mode" aria-label="Mode">${['check','suggest','auto'].map((x,i)=>opt(x,[T('只检查','Check only'),T('建议修正','Suggest edits'),T('自动修正（仅明确项）','Auto · exact evidence')][i],p.mode)).join('')}</select>${B('check',T('开始核验 →','Check report →'),'primary big')}</div>
 <label class="space"><input type="checkbox" id="numbersOnly" ${p.numbersOnly?'checked':''}> ${T('只核对数值，不强制补齐缺失引用（已有引用仍会核对）','Check values without requiring missing citations. Existing citations are checked.')}</label>
 <small>${T('核验后，项目和历史保存在本浏览器，可在“我的项目”管理。','Checked projects stay in this browser. Manage them in Projects.')}</small></article>`
}
const bad=e=>!['MATCH','MANUAL'].includes(e.status);
function counts(r){return r?`${r.verified} ${T('已核验','verified')} · ${r.human} ${T('人工','manual')} · ${T('待处理 ','Open ')}${pending({r})}${r.supported?' ('+r.supported+' '+T('仅找到支持记录','lookup only')+')':''} · ${T('其中未覆盖 ','Including uncovered ')}${r.unparsed.length}`:'—'}
function current(){return p.r?.entries[focus]}
function showReport(r){
 let pos=0,s='';const chars=Array.from(p.text);for(const [i,e] of r.entries.entries()){
  s+=H(chars.slice(pos,e.start).join(''))
  const t=e.revised,ref=/\[[^\]]*\]|【[^】]*】/g;
  let html=H(t).replace(ref,v=>`<button data-act="loc:${i}">${v}</button>`);
  if(e.relation&&e.status!=='MATCH')html=sentenceMark(html);
  s+=`<span data-point="${i}" data-state="${H(e.status)}" class="${focus===i?'on':''}">${html}</span>`;pos=e.stop
 }
 return s+H(chars.slice(pos).join(''))
}
function detailedFacts(e){
 const f=src(),idx=e.row,keys=f.rule.keys;
 const col=e.value_col??f.rule.value;
 const around=new Set([...e.rows,...e.dependencies.filter(d=>d.primary).map(d=>Number(d.ref.slice(1))-1)]);
 for(const j of [idx,...around].filter(x=>x!=null)){if(j>0)around.add(j-1);if(j+1<f.rows.length)around.add(j+1)}
 const fs=e.fields.map((a,j)=>({...a,state:a.state,label:a.column}));
 fs.push({label:T('引用','Reference'),claim:e.suggested_ref&&e.ref?T('已引 ','Cited ')+e.ref:e.ref,raw:e.suggested_ref?T('建议 ','Suggested ')+e.suggested_ref:e.row==null?'—':'R'+(e.row+1),state:!e.ref||idx==null?'MISSING':fs.some(x=>keys.includes(x.index)&&x.state!=='MATCH')?'DIFF':'MATCH'});
 if(f.rule.unit==null)fs.push({label:T('单位','Unit'),claim:e.unit||'—',raw:T('原表未提供','Not supplied'),state:e.unit_state});
 return `<div class="spread"><h2>${T('字段与证据','Fields & evidence')}</h2>${B('diff',only?T('所有字段','Show all'):T('仅看差异','Differences'))}</div>
 <small>${H(display(f))} · ${H(cellLabel(f,idx,col))} · ${H(f.sha.slice(0,10))}</small>
 <div class="scroll"><table><tr><th>${T('核对项','Field')}</th><th>${T('声明','Claim')}</th><th>${T('来源','Source')}</th></tr>
 ${fs.filter(a=>!only||a.state!=='MATCH').map(a=>`<tr class="${a.state==='MATCH'?'good':a.state==='DIFF'?'bad':a.state==='MANUAL'?'manual':'warn'}"><td>${a.state==='MATCH'?'✓':a.state==='DIFF'?'×':a.state==='MANUAL'?'✎':'!'} ${H(a.label)}</td><td>${H(a.claim||'—')}</td><td>${H(a.raw??'—')}</td></tr>`).join('')}</table></div>
 ${e.unit_state==='UNRESOLVED'?info(T('原表没有单位，修正引用不会确认单位。','The source has no unit. Changing a citation cannot confirm it.'),'warn'):''}
 ${e.unit_state==='NOT_SPECIFIED'?info(T('核验所选字段，不含单位。','Unit excluded from this check.')):''}
 <details open><summary>${T('原表定位','Source rows')} · ${H(e.ref)}</summary><div class="scroll"><table><thead><tr><th>Ref</th>${f.columns.map(c=>'<th>'+H(c)+'</th>').join('')}</tr></thead><tbody>
 ${[...around].sort((a,b)=>a-b).map(i=>`<tr id="rr${i}"><td>R${i+1}<br><small>L${f.lines?.[i]||i+2}</small></td>${f.rows[i].map((v,j)=>`<td data-at="${i}-${j}" class="${i===idx&&fs.some(a=>a.index===j&&a.state==='DIFF')?'bad':i===idx&&j===col?'focus':''}">${H(v)}${f.formulas?.[cellLabel(f,i,j)]?`<small> ${H(f.formulas[cellLabel(f,i,j)])}</small>`:''} </td>`).join('')}</tr>`).join('')}</tbody></table></div></details>
 <details open><summary>${T('跨文件依据','Linked evidence')} · ${e.dependency_count}</summary>
 ${e.dependencies.map(d=>`<p>${tag(({SELECTED:T('选用行','Selected'),ALTERNATIVE:T('备选行','Alternative'),CONFLICT:T('冲突','Conflict'),SUPPORTS:T('一致','Agrees')})[d.relation]||d.relation,d.relation==='CONFLICT'?'conflict':d.primary?'manual':'gray')} ${H(display(d))} · ${H(d.ref)} ${H(d.cell)} · ${H(d.value+' '+d.unit)} ${H(d.formula)}</p>`).join('')||info(T('缺少匹配记录。','No matching record.'))}
 ${p.r.notes.map(n=>info(n.name+' · '+(n.missing?.join(', ')||T('文档仅供人工对照','Context only')))).join('')}
 ${p.files.filter(f=>f.text).map(f=>`<details><summary>${H(display(f))}</summary><pre>${H(f.text)}</pre></details>`).join('')}</details>`
}
function reviewPanel(e){
 return `${reviewTop(e)}
 ${p.mode==='check'?'':`<details ${['SEMANTIC_REVIEW','SOURCE_CONFLICT'].includes(e.status)?'open':''}><summary>${T('人工补证与批注','Evidence & notes')}</summary>
 <label>${T('审阅人','Reviewer')}<input id="who" value="${H(e.reviewer||localStorage.oaName||'')}"></label>
 <label>${T('证据位置、选择理由或批注','Evidence location, reason or comment')}<textarea id="reason" rows="2">${H(e.note)}</textarea></label>
 ${p.files.some(f=>f.text)?`<label>${T('选取补充材料（人工依据）','Choose a supporting passage')}<select id="context"><option value="">—</option>${p.files.map((f,i)=>f.text?opt(i,display(f),e.context?.file):'').join('')}</select></label><label>${T('原文行号','Passage line')}<input id="contextLine" type="number" min="1" value="${e.context?.line||1}"></label>`:''}
 ${e.review_time?`<small>${H(stamp(e.review_time))} · ${H(e.reviewer)}</small>`:''}${e.context?`<blockquote>${H(e.context.name)} · L${e.context.line}<br>${H(e.context.text)}</blockquote>`:''}
 ${e.conflict?`<label><input type="checkbox" id="choose" ${e.resolved?'checked':''}> ${T('有依据地选用当前主表','Use primary source with reason')}</label>`:''}
 ${src().rule.unit==null?`<label>${T('外部材料明确给出的单位（可空）','Unit from external evidence (optional)')}<input id="unitProof" value="${H(e.unit)}"></label>`:''}
 <div class="row space">${B('attest',T('保存理由并重查','Save & recheck'))}${B('comment',T('添加批注','Comment'))}</div></details>`}
 ${p.comments.filter(c=>c.original===e.original).map(c=>`<p class="line">${H(c.who)} · ${stamp(c.time)}<br>${H(c.note)}</p>`).join('')}
`
}
function checking(){
 if(guide)return tour()+(guide>=4?results():'');
 if(p.r)return results()+'<details class="changeInputs" id="edit"><summary>'+T('编辑报告和字段','Edit report & fields')+'</summary><input id="name" aria-label="Project" value="'+H(p.name)+'">'+entry()+'</details>';
 return `<div class="spread"><input id="name" aria-label="Project" placeholder="${T('项目名称','Project name')}" value="${H(p.name)}"><div class="row">${B('go:history',T('历史与批注','History'))}${link('/batch',T('对照两张表','Compare tables'))}${link('/paper',T('论文工作区','PDF review'))}</div></div>
 ${steps()}<section><details ${p.r?'':'open'} id="edit"><summary>${T('原始数据与字段设置','Source & field mapping')} · ${H(src()?display(src()):T('请导入','Add a file'))}</summary>${entry()}</details></section>${results()}`
}
function readForm(){
 if($('text'))p.text=$('text').value;
 if($('name'))p.name=$('name').value;
 if($('mode'))p.mode=$('mode').value
}
function payload(){return {priorInventory:p.priorInventory,numbersOnly:!!p.numbersOnly,contextMode:p.contextMode||'auto',excludeContext:p.excludeContext||[],source:src(),documentMap:p.files.map((_,i)=>i===p.primary?-1:i>p.primary?i-1:i),others:p.files.filter(x=>x!==src()),text:p.text,rule:src().rule,mode:p.mode,edits:p.edits,comments:p.comments}}
async function verify(push=true){
 if(!src()?.rows?.length||!p.text.trim())throw Error(T('请导入原始表格并输入报告。','Select a table and provide a report.'));
 if(!src().rule.keys.length||src().rule.value<0)throw Error(T('请至少选择一个条件和一个指标。','Choose a key and a metric.'));
 const data=payload(),seq=++gen;
 const result=await api(data);if(seq!==gen)return;
 if(!p.r)focus=firstOpen(result);
 if(p.proofs)p.proofs=result.unparsed.map((g,j)=>p.proofs[j]?.text===g.text&&p.proofs[j].line===g.line?p.proofs[j]:null);
 p.r=result;if(guide===4&&!result.pending){guide=5;localStorage.oaFirstDone='1'}
 p.name=p.name.trim()||display(src());
 if(push){p.versions.unshift(versionRecord(result));p.versions=p.versions.slice(0,30)}
 await persist();
 if(page!=='check')go('check');else render();
 $(guide?'view':'results')?.scrollIntoView({block:'start'})
}
async function alter(kind){
 const e=current();if(!e)return;
 const meta={who:$('who')?.value.trim(),note:$('reason')?.value.trim()};
 if(kind!=='accept'&&(!meta.who||!meta.note))throw Error(T('请填写审阅人及依据。','Enter reviewer and evidence.'));
 if(meta.who)localStorage.oaName=meta.who;
 if(kind==='comment'){p.comments.push({...meta,original:e.original,time:now()});await persist();render();return}
 const before=copy(p.edits),edit={...before[focus],original:e.original,time:now()};
 if(kind==='accept')edit.accept=true;
 else Object.assign(edit,{context:$('context')?.value?{file:Number($('context').value),line:Number($('contextLine').value)}:null,unit:$('unitProof')?.value.trim(),choose:$('choose')?.checked,reviewer:meta.who,note:meta.note});
 p.edits[focus]=edit;
 try{await verify();undo.push(before);render()}catch(err){p.edits=before;throw err}
}
function navigateIssue(n){return stepReview(n)}
function highlight(i,scroll=false){
 const e=p.r?.entries[i];if(!e)return;
 $('facts').innerHTML=facts(e);
 const cell=document.querySelector(`[data-at="${e.row}-${e.value_col??src().rule.value}"]`);
 if(cell){
  cell.classList.add('focus');
  if(scroll){
   $('facts').scrollIntoView({block:'start'});
   const bounds=cell.getBoundingClientRect();
   if(bounds.bottom>innerHeight-12||bounds.top<$('head').getBoundingClientRect().bottom||bounds.right>innerWidth||bounds.left<0||cell.offsetLeft+cell.offsetWidth>cell.closest('.scroll').clientWidth)
    cell.scrollIntoView({block:'nearest',inline:'nearest'})
  }
 }
}

async function upload(items,forceReport=false){
 readForm();
 const before=copy(p);p.fieldsOK=false;
 try{
 for(const file of items){
  const report=forceReport||(/\.(docx|pdf|txt|md)$/i.test(file.name)&&!p.text.trim());
  toast(T('正在读取 ','Reading ')+file.name);
  if(!file||file.size>32*1024*1024)throw Error(T('文件过大','File too large'));
  if(report&&/\.docx$/i.test(file.name)){
   const text=(await api('document',file)).text;
   p.firstWord=null;p.docx=file;p.report=file.name;p.text=text;invalidate()
  }else{
   const parsed=await api(report?'intake':'source',file);
   if(report){
    const t=parsed.map(x=>x.text).filter(Boolean).join('\n');
    if(!t.trim())throw Error(T('未提取到文本','No readable text'));
    p.firstWord=null;p.docx=null;p.text=t;p.report=file.name;invalidate()
   }else{
    for(const f of parsed){
     if(f.rows.length)f.rule=keysAuto(f);p.files.push(f)
    }
    if(!src()?.rows.length)p.primary=files()[0]?.[0]??0;
    invalidate()
   }
  }
 }
 rankSheets();if(!src()?.rows?.length&&p.text){inside=p.text;go('internal');return}
 $('live').hidden=true;
 if(page!=='check')go('check');else render()
 }catch(e){p=before;render();throw e}
}
async function bundle(confirmed=false,override=''){
 if(p.r?.engine!==deskBuild){await verify();return toast(T('已重查，请确认结果后再导出。','Rechecked. Confirm the new result before exporting.'))}
 if(p.docx&&!confirmed){
  const layout=await wordPlan(p);
  if(layout.mode==='rebuilt')return deliveryDialog(T('请确认版式变化','Review layout changes'),previewBody(p,layout.mode))
 }
 const data=payload();
 if(p.docx)data.docx=await encodeWord(p.docx);
 const format=override||$('format').value,digest=p.r.digest;
 const blob=await api({...data,action:'bundle',format});
 dl(blob,'OmniAgent-'+digest.slice(0,8)+(format==='tracked'?'-tracked.docx':'.'+format));
 p.exports=[{time:now(),format,digest},...p.exports||[]].slice(0,100);await persist()
}
function render(){
 document.body.classList.toggle('reviewing',page==='check'&&!!p.r);head();$('view').innerHTML=({home,check:checking,history:historyView,tools:toolsView,templates:templateView,help:helpView}[page]||hub)()
}
function route(){const k=location.hash==='#projects'?'history':location.hash.slice(1);pane(Object.hasOwn(navs(),k)?k:'home')}
async function act(cmd){
 const [a,b,c]=cmd.split(':');const i=Number(b);
 readForm();
 if(a.startsWith('period'))return periodAction(a,b);
 if(a.startsWith('delivery'))return deliveryAction(a,b);
 if(a.startsWith('focus'))return focusAction(a,b);
 switch(a){
 case 'showSheet':{
  const btn=document.querySelector('.mobile-source');
  btn.setAttribute('aria-expanded',String(btn.getAttribute('aria-expanded')!=='true'));
  btn.querySelector('span').textContent=btn.getAttribute('aria-expanded')==='true'?'−':'+';
  if(btn.getAttribute('aria-expanded')==='true')btn.scrollIntoView({block:'start'});return
 }
 case 'go':go(b);return;
 case 'lang':en=!en;localStorage.oaDeskLang=en?'en':'zh';break;
 case 'new':if(guide)localStorage.oaFirstDone='1';reset();go('check');return;
 case 'pick':$('pick').click();return;
 case 'word':importInside=false;$('word').click();return;
 case 'remove':p.files.splice(i,1);p.primary=files()[0]?.[0]??0;invalidate();break;
 case 'try':return loadExample(i);
 case 'check':{
  if(src()&&needsConfirmation(src())&&!p.fieldsOK){openMap=true;render();$('fieldEdit')?.scrollIntoView();return toast(T('多个指标可能同义，请确认映射后再检查。','Confirm ambiguous metrics before checking.'))}
  const chosen=p.primary;
  if(!p.r&&!p.pinned)rankSheets();
  if(p.primary!==chosen){render();return toast(T('已根据正文推荐更匹配的工作表。请确认后再次核验。','A better matching sheet was found. Review it and check again.'))}
  return verify()
 }
 case 'next':return navigateIssue(1);
 case 'prev':return navigateIssue(-1);
 case 'accept':if(guide===4||localStorage.oaNext==='1')return extraAction('advance');return alter(a);
 case 'attest':case 'comment':return alter(a);
 case 'undo':
  if(undo.length)p.edits=undo.pop();
  else if(p.mode==='auto'||Object.keys(p.edits).length){p.mode='suggest';p.edits={}}
  else return toast(T('没有修订','No edits'));
  return verify();
 case 'filter':filter=!filter;break;
 case 'diff':only=!only;break;
 case 'copy':await navigator.clipboard.writeText(p.r.revised);return toast(T('已复制完整修订稿','Revision copied'));
 case 'bundle':return bundle();
 case 'item':case 'loc':focus=i;if(a==='loc'){filter=false;issueType=''}render();highlight(i,a==='loc');centerActive();if(a==='item'&&innerWidth<=860)$('review').scrollIntoView({block:'nearest'});return;
 case 'open':{const x=all.find(x=>x.id===b);if(!x)return;return resumeProject(x)}
 default:return extraAction(a,b,c)
 }
 render()
}
async function locked(fn){
 if(busy)return;
 busy=true;document.body.inert=true;document.body.style.cursor='progress';
 try{await fn()}finally{busy=false;document.body.inert=false;document.body.style.cursor=''}
}
document.addEventListener('click',ev=>{
 const a=ev.target.closest('[data-act]');if(a){ev.preventDefault();run(()=>locked(()=>act(a.dataset.act)))}
 else if(ev.target.closest('[data-point]'))run(()=>act('loc:'+ev.target.closest('[data-point]').dataset.point))
});
$('live').onclick=()=>$('live').hidden=true;
$('view').addEventListener('pointerover',ev=>{const x=ev.target.closest('[data-point]');if(x)highlight(Number(x.dataset.point))});
$('view').addEventListener('pointerout',ev=>{if(ev.target.closest('[data-point]')&&current())$('facts').innerHTML=facts(current())});
document.addEventListener('keydown',ev=>{
 if(!p.r||page!=='check'||ev.ctrlKey||ev.metaKey||ev.altKey||ev.target.matches('input,textarea,select')||$('modal').open)return;
 if(['j','k','ArrowLeft','ArrowRight'].includes(ev.key)){ev.preventDefault();navigateIssue(['j','ArrowRight'].includes(ev.key)?1:-1)}
});
document.addEventListener('input',ev=>{
 if(ev.target.id==='text'){
  p.text=ev.target.value;if(p.docx){p.firstWord??=p.docx;toast(T('手动编辑正文后将按纯文本导出，初始 Word 可在交付预览中下载。','Manual edits switch to plain text. Get the initial Word in Preview.'))}p.docx=null;p.report='';invalidate();$('results')?.remove()
 }
 if(ev.target.id==='inside'){inside=ev.target.value;$('insideResult').innerHTML=''}
 if(ev.target.id==='name')p.name=ev.target.value;
});
document.addEventListener('change',ev=>run(async()=>{
 const x=ev.target;
 if(x.id==='inside')inside=x.value;
 if(x.id==='word'&&importInside){
  importInside=false;const f=x.files[0];x.value='';if(!f)return;
  await locked(async()=>{inside=/\.docx$/i.test(f.name)?(await api('document',f)).text:(await api('intake',f)).map(y=>y.text).filter(Boolean).join('\n');render()});return
 }
 if(x.id==='replaceSource'){const f=x.files[0];x.value='';if(f)await locked(()=>replaceSource(f));return}
 if(x.id==='autoNext'){localStorage.oaNext=x.checked?'1':'0';return}
 if(x.id==='issueType'){issueType=x.value;render();return}
 if(x.id==='numbersOnly'){p.numbersOnly=x.checked;invalidate();return render()}
 if(x.id==='pick'||x.id==='word'){const items=[...x.files];x.value='';if(items.length)await locked(()=>upload(items,x.id==='word'));return}
 if(x.id==='source'){p.pinned=true;p.fieldsOK=false;p.primary=Number(x.value);invalidate();render()}
 if(x.id==='mode'){p.mode=x.value;p.edits={};undo=[];if(p.r)await locked(()=>verify());return}
 if(x.dataset.role!=null){
  const vals=[...document.querySelectorAll('[data-role]')].map(x=>x.value);
  if(x.value==='unit')vals.forEach((v,j)=>{if(j!==Number(x.dataset.role)&&v===x.value)vals[j]='skip'});
  openMap=true;const values=vals.flatMap((v,i)=>v==='value'?[i]:[]);
  p.pinned=true;p.fieldsOK=false;src().rule={...(values.length>1?{values}:{}),keys:vals.flatMap((v,i)=>v==='key'?[i]:[]),unit:vals.includes('unit')?vals.indexOf('unit'):null,value:vals.indexOf('value')};invalidate();render()
 }
 if(x.id==='share')await importShare(x)
}));
for(const event of ['dragover','drop','dragleave'])document.addEventListener(event,ev=>{
 if(!ev.dataTransfer?.types.includes('Files'))return;
 ev.preventDefault();$('drop')?.classList.toggle('drag',event==='dragover');
 if(event==='drop'){const items=[...ev.dataTransfer.files];run(()=>locked(async()=>{
 if(page==='internal'){const dt=new DataTransfer();dt.items.add(items[0]);$('word').files=dt.files;importInside=true;setTimeout(()=>$('word').dispatchEvent(new Event('change',{bubbles:true})),0);return}
 if(guide)reset();
 await upload(items,!!ev.target.closest('#text')&&items.length===1)
 }))}
});
addEventListener('hashchange',route);
addEventListener('DOMContentLoaded',()=>run(async()=>{
 templates=await (await fetch('/templates.json')).json();all=(await dbop('getAll')).sort((a,b)=>b.modified.localeCompare(a.modified));route()
}));
