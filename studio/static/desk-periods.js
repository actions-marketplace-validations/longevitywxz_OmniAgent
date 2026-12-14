'use strict';
// User-controlled time is separate from the report. Never infer human effort from timestamps.
let clockProject='',clockStart=0;
const timeKey=id=>'oa-local-effort:'+id;
function periodLabel(period){
 if(typeof period!=='object')return String(period);
 return [period.year,period.quarter?'Q'+period.quarter:null,period.month?String(period.month).padStart(2,'0'):null].filter(Boolean).join('-')
}
function seriesLinks(x){
 return x?.r?`<div class="series-nav"><strong>${H(x.name)}</strong>
 ${B('periodPanel:'+x.id,T('连续复核','Review cycles')+' · '+periodChain(x).length)}
 ${B('periodNew:'+x.id,T('新一期','Next period'))}</div>`:''
}
function savedMs(id){
 const ms=Number(localStorage.getItem(timeKey(id)));
 return Number.isSafeInteger(ms)&&ms>=0?ms:0
}
function measured(id){
 return savedMs(id)+(id===clockProject?Math.max(0,Math.round(performance.now()-clockStart)):0)
}
function stopTiming(){
 if(!clockProject)return;
 const id=clockProject,ms=measured(id);
 clockProject='';
 localStorage.setItem(timeKey(id),String(ms));paintTime()
}
function showTime(id){
 const ms=measured(id),s=Math.floor(ms/1000);
 return ms||clockProject===id?Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):T('未计时','Not timed')
}
function paintTime(){
 for(const label of document.querySelectorAll('[data-timed]'))label.textContent=showTime(label.dataset.timed);
 for(const btn of document.querySelectorAll('[data-act="periodTime"]'))btn.textContent=clockProject===p.id?T('暂停计时','Pause timer'):T('复核计时','Start timer')
}
addEventListener('pagehide',stopTiming);
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopTiming()});
setInterval(()=>{if(clockProject)paintTime()},1000);

function periodBar(){
 return `<div class="period-bar">
 <button data-act="periodPanel:${H(p.id)}"><b>${T('连续复核','Review cycles')}</b> · ${periodChain(p).length}</button>
 <button data-act="periodNew:${H(p.id)}">${T('新一期','Next period')} ↗</button>
 <button data-act="periodTime">${clockProject===p.id?T('暂停计时','Pause timer'):T('复核计时','Start timer')}</button>
 <span data-timed="${H(p.id)}">${showTime(p.id)}</span>
 <small>${T('主动开启，切换项目或隐藏页面自动暂停。','Opt in. Switching projects or hiding this page pauses the timer.')}</small></div>`
}
function periodChain(x){
 const known=new Map(all.map(v=>[v.id,v])),seen=new Set(),list=[];
 while(x?.r&&!seen.has(x.id)){
  list.push(x);seen.add(x.id);x=known.get(x.parentProject)
 }
 return list.reverse()
}
function periodSummary(x){
 const r=x.r;
 return {source_sha:x.files[x.primary].sha,report_sha:r.digest,engine:r.engine||null,updated:x.modified,
  statements:r.entries.length,verified:r.verified,manual:r.human,uncovered:r.unparsed.length,
  open:pending(x),scope_gap:r.scopeGap||null,affected:x.impact?.rows.length??null,requires_note_review:x.impact?.notes?.length||0,
  checked_ms:measured(x.id)||null,word_base:x.docx?'word':'text',previous_source_sha:x.impact?.before||null,
  previous_report_sha:x.impact?.priorDigest||null,paired_draft:!!x.impact?.paired}
}
function periodPanel(x){
 const list=periodChain(x);
 const history=list.map((v,i)=>{
  const s=periodSummary(v),previous=list[i-1];
  const changed=previous&&s.previous_report_sha&&
    (previous.r.digest!==s.previous_report_sha||previous.files[previous.primary].sha!==s.previous_source_sha);
  return `<article class="period-item">
   <div class="spread"><b>${H(v.name)}</b>${tag(s.open?T('待处理 ','Open ')+s.open:T('无待办','No open items'),s.open?'warn':'good')}</div>
   <small>${H(stamp(s.updated))} · ${H(v.files[v.primary].name)} · ${H(s.source_sha.slice(0,10))}</small>
   <div class="period-stats">
   <span>${T('自动核对','Verified')} <b>${s.verified} / ${s.statements}</b></span>
   <span>${T('受影响','Changed')} <b>${s.affected??'—'}</b></span>
   <span>${T('缺依据','Uncovered')} <b>${s.uncovered}</b></span>
   <span>${T('复核计时','Timed')} <b data-timed="${H(v.id)}">${showTime(v.id)}</b></span></div>
   ${changed?info(T('上期项目后来又有修改。变化比较保留创建本期时的快照。','The parent changed later. Comparison uses the snapshot at creation.'),'warn'):''}
   ${s.requires_note_review?info(T('上期意见需重查 ','Recheck prior notes ')+s.requires_note_review,'warn'):''}
   <div class="row">${B('deliveryOpen:'+v.id,T('打开本期','Open period'))}
   ${v.impact?B('deliveryChanges:'+v.id,T('查看变化','View changes')):''}
   ${B('periodNew:'+v.id,T('从此期继续','Continue from here'))}</div></article>`
 }).reverse().join('');
 deliveryDialog(T('连续复核','Review cycles'),`<p>${T('按实际更新路径回溯。旧批注不算本期确认。','Follow this branch back to its source. Previous notes do not count as new approvals.')}</p>
 ${list[0]?.parentProject?info(T('较早项目已不在此浏览器，时间线从可用记录开始。','Earlier project unavailable in this browser.'),'warn'):''}
 <div class="period-list">${history}</div>
 <p><small>${T('摘要含文件和正文指纹、数量与主动计时，不含原文、文件名或审阅人。未计时记为空。','Summary includes hashes, counts and opt-in time. Missing time is null. No text, filenames or reviewers.')}</small></p>
 ${B('periodExport:'+x.id,T('下载多期摘要 JSON','Download cycle summary'),'primary')}`)
}
function periodForm(x){
 const src=x.files[x.primary];
 deliveryDialog(T('开始新一期','Start a new period'),`<p>${H(x.name)} · ${H(src.columns.join(' / '))}</p>
 <div class="period-form">
 <label>${T('本期名称','New project name')}<input id="periodName" maxlength="100" placeholder="${T('可选，例如四月周报','Optional name')}"></label>
 <label>${T('本期原表（必选）','New source (required)')}<input id="periodFile" type="file" accept=".xlsx,.xls,.csv,.tsv,.json"></label>
 <label>${T('本期 Word（可选）','New Word report (optional)')}<input id="periodDoc" type="file" accept=".docx"></label>
 <label>${T('或粘贴本期正文','Or paste a new draft')}<textarea id="periodText" rows="3" maxlength="100000" placeholder="${T('两者均留空将沿用上一期修订稿。','Leave both empty to carry over the last revision.')}"></textarea></label></div>
 <p><small>${T('新稿与上期按条件和指标对照。新增、缺失或无法唯一匹配的声明单列，上一期文件保留。','Match by conditions and metric. Additions, omissions and ambiguous claims are listed separately. Previous files remain available.')}</small></p>
 ${x.files.length>1?info(T('此入口仅替换主表，辅助文件沿用上期版本。需要更换辅助文件时请新建项目。','This replaces only the primary source. Start a new project to change supporting files.'),'warn'):''}
 <div id="periodError" role="alert"></div>
 <div class="row">${B('periodRun:'+x.id,T('创建并核验','Create and verify'),'primary') }${B('cancel',T('取消','Cancel'))}</div>`)
}
async function periodRun(x){
 const sourceFile=$('periodFile').files[0],word=$('periodDoc').files[0];
 const text=$('periodText').value,name=$('periodName').value.trim();
 if(!sourceFile)throw Error(T('请先选择本期原表。','Select a source first.'));
 if(word&&text.trim())throw Error(T('Word 和粘贴正文只能选择一种。','Use Word or pasted text, not both.'));
 const source=await readReplacement(x,sourceFile);
 if(!word&&!text.trim()&&source.sha===x.files[x.primary].sha)throw Error(T('原表未变，请添加本期报告或选择新表。','Same source. Add a new draft or select a new source.'));
 let base;
 if(word||text.trim()){
  const draft=word?(await api('document',word)).text:text;
  if(!draft.trim())throw Error(T('报告没有可用正文。','No readable report text.'));
  base={file:word||null,text:draft,paired:true,mode:word?'preserved':'plain'}
 }else base=await wordForNext(x,source);
 if(!base)return;
 await applySource(x,source,{...base,name});
 $('modal').close()
}
async function periodAction(a,b){
 const x=b?all.find(v=>v.id===b):p;
 if(!x?.r)return;
 if(a==='periodTime'){
  if(clockProject)stopTiming();else{clockProject=p.id;clockStart=performance.now();paintTime()}
  return
 }
 if(a==='periodScope')return showScope(x);
 if(a==='periodPanel')return periodPanel(x);
 if(a==='periodExport')return saveJSON({schema:1,kind:'review-cycles',periods:periodChain(x).map(periodSummary)},'OmniAgent-cycles.json');
 if(a==='periodNew'){
  if(x.r.engine!==deskBuild||!x.r.inventory){$('modal').close();await resumeProject(x);return toast(T('旧项目已重查，请确认后再建新一期。','Rechecked the earlier project. Review before continuing.'))}
  return periodForm(x)
 }
 if(a==='periodRun')try{await periodRun(x)}catch(err){
  if(!$('periodError'))throw err;
  $('periodError').textContent=err.message
 }
}

// Fresh reports may reorder or omit statements. Only pair unique identities.
function statementIdentity(e,r){
 const rel=e.relation,keys=r.rule.keys;
 if(rel){
  const sem=e.semantic||rel.semantic;
  if(!sem?.current_period||!sem.base_period||!rel.evidence?.length)return '';
  return raw(['relationship',e.metric,rel.op,rel.evidence.map(a=>a.conditions),sem.current_period,sem.base_period])
 }
 const values=keys.map(k=>e.fields.find(f=>f.index===k)?.claim);
 if(values.some(v=>!v)||!e.metric)return '';
 return raw(['point',e.metric,values])
}
function alignDrafts(before,after){
 const count=fields=>{const by=new Map();for(const f of fields)by.set(f.identity,(by.get(f.identity)||0)+1);return by};
 const a=count(before.fields),b=count(after.fields),byKey=new Map(before.fields.map((f,j)=>[f.identity,j]));
 const used=new Set(),rows=[];
 const unclear=T('无法唯一对应','Ambiguous identity');
 for(const [i,v] of after.fields.entries()){
  const k=v.identity;
  if(k&&a.get(k)===1&&b.get(k)===1){
   const j=byKey.get(k);used.add(j);
   const old=before.fields[j],row=changeRows({fields:[old]},{fields:[v]})[0];
   if(row.changes.length)rows.push({...row,i})
  }else rows.push({i,v,changes:[k&&!a.has(k)&&b.get(k)===1?T('新增','Added'):unclear]})
 }
 before.fields.forEach((old,j)=>{
  if(!used.has(j)){
   const k=old.identity;
   rows.push({i:-1,old,changes:[k&&!b.has(k)&&a.get(k)===1?T('上期有，本期未列','Not in this draft'):unclear]})
  }
 });
 return rows
}

function scopeWarning(r){
 const gap=r.scopeGap;
 if(!gap)return '';
 return info(T(
  `请确认本期范围。上期有 ${gap.claims} 项声明和 ${gap.uncovered} 段未核实文字在本期未能对应，可能已删减或变更期间。暂按待复核稿导出。`,
  `Review this period's scope. ${gap.claims} prior claims and ${gap.uncovered} uncovered passages have no match. Check omissions and changed periods before delivery.`
 ),'warn')
}

function scopeLink(x){
 return x.r.scopeGap?B('periodScope:'+x.id,T('范围变化 · 查看上期未对应内容','Scope changes · see prior items'),'choice'):''
}
function showScope(x){
 const parts=[];
 for(const kind of ['claims','uncovered']){
  const present=new Map();
  for(const key of x.r.inventory[kind])present.set(key,(present.get(key)||0)+1);
  for(const [i,key] of x.priorInventory[kind].entries()){
   if(present.get(key)){present.set(key,present.get(key)-1);continue}
   const text=x.inventoryText?.[kind]?.[i];
   parts.push(`<li>${tag(kind==='claims'?T('上期声明','Prior claim'):T('未覆盖','Uncovered'),'warn')} ${H(text||T('请查看上期报告','See the previous report'))}</li>`)
  }
 }
 deliveryDialog(T('范围变化','Scope changes'),scopeWarning(x.r)+'<ul>'+parts.join('')+'</ul>'+B('deliveryOpen:'+x.id,T('返回本期报告','Open current report')))
}
