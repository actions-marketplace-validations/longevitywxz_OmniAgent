'use strict';
const $=id=>document.getElementById(id), H=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])), raw=JSON.stringify, copy=structuredClone, now=()=>new Date().toISOString(), stamp=x=>new Date(x).toLocaleString();
let en=(localStorage.oaDeskLang||navigator.language).startsWith('en'), T=(a,b)=>en?b:a;
const B=(a,t,c='')=>`<button type="button" data-act="`.concat(a,`" class="`,c,`">`,H(t),'</button>'),opt=(k,v,j)=>`<option value="${H(k)}" ${String(k)===String(j)?'selected':''}>${H(v)}</option>`;
const tag=(label,c='gray')=>`<span class="pill ${c}">${H(label)}</span>`,link=(path,label)=>`<a class="btn" href="${H(path)}">${H(label)}</a>`;
const fmt=s=>H(s).replace(/\n/g,'<br>'),info=(s,cls='gray')=>`<div class="notice ${cls}">${H(s)}</div>`;
const states={MATCH:['✓ 已核验','✓ Verified','good'],MANUAL:['✎ 人工补证','✎ Manual evidence','manual'],SOURCE_CONFLICT:['⇄ 来源冲突','⇄ Source conflict','conflict'],GROUP_CONFLICT:['⇄ 同组冲突','⇄ Conflicting rows','conflict'],VALUE_MISMATCH:['× 数值错误','× Wrong value','bad'],CITATION_KEY_MISMATCH:['× 引用条件错误','× Wrong reference','bad'],CITATION_INVALID:['! 无效引用','! Invalid reference','bad'],UNIT_MISMATCH:['× 单位错误','× Wrong unit','bad'],SUPPORTED:['! 缺少引用','! Citation needed','warn'],SEMANTIC_REVIEW:['! 语义待确认','! Meaning unconfirmed','warn'],KEY_NOT_FOUND:['? 未找到条件','? No matching record','gray'],CLAIM_UNIT_MISSING:['! 缺少单位','! Missing unit','warn'],CLAIM_KEY_MISSING:['! 缺少条件','! Missing key','warn'],NONE:['○ 未覆盖','○ Not checked','gray']};
function state(code){const s=states[code]||['! 待确认','! Review','warn'];return tag(s[+en],s[2])}
function toast(s,bad=false){$('live').textContent=s;$('live').className=bad?'bad':'good';$('live').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('live').hidden=true,5500)}
function run(fn){Promise.resolve().then(fn).catch(e=>toast(e.message,true))}
function dl(blob,name){const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)}
function saveJSON(x,name){dl(new Blob([raw(x,null,2)],{type:'application/json'}),name)}
async function api(data,file){
 const res=await fetch(file?'/api/'+data:'/api/desk',{method:'POST',headers:{'X-Workspace':'local','X-Pdf-Name':encodeURIComponent(file?.name||'')},body:file||raw(data)});
 if(!res.ok)throw Error((await res.json()).error);
 return res.headers.get('Content-Type').includes('zip')?res.blob():res.json()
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
const keysAuto=f=>{const col=f.columns,u=col.findIndex(x=>/^(单位|币种|unit|units|currency)$/i.test(x));let v=col.findIndex((x,i)=>i!==u&&/销售额|准确率|accuracy|amount|sales|销量|数值|金额|吞吐量|p95|latency|速率|收入|revenue|value|score/i.test(x));if(v<0)v=col.length-1-(u===col.length-1);return {value:v,unit:u<0?null:u,keys:col.map((x,i)=>i).filter(i=>i!==u&&i!==v)}};
async function persist(){
 p.modified=now();await dbop('put',copy(p));all=[copy(p),...all.filter(x=>x.id!==p.id)]
}
const navs=()=>({home:T('工作空间','Workspace'),check:T('核验报告','Check report'),history:T('项目与证据','Projects'),tools:T('计算复核','Calculate'),templates:T('模板与案例','Templates'),help:T('帮助与设置','Help')});
function head(){
 document.documentElement.lang=en?'en':'zh-CN';
 $('head').innerHTML=`<div><a href="#home" class="brand"><img src="/mark.svg" alt="">OmniAgent <small>Studio</small></a><nav>${Object.entries(navs()).map(([k,v])=>B('go:'+k,v,page===k?'on':'quiet')).join('')}</nav><div class="row">${B('lang',en?'中文':'EN','quiet')}${B('new',T('＋ 新建','＋ New'),'primary')}</div></div>`
}
function go(to){if(location.hash==='#'+to)render();else location.hash=to}
function pane(name){page=name;render();window.scrollTo(0,0)}
function reset(){p=fresh();focus=0;undo=[];gen++;only=false;filter=false}
function invalidate(){p.r=null;p.edits={};undo=[];gen++;focus=0}
function sourcePanel(){
 const f=src();
 return `<button id="drop" class="drop" data-act="pick"><b>＋ ${T('拖入原始数据，或点此选择','Drop source files or browse')}</b><small>Excel · CSV · TSV · PDF · Word · JSON</small></button>
 ${p.files.length?`<div class="row">${p.files.map((x,i)=>`<span class="file">${H(display(x))} ${B('remove:'+i,'×','quiet')}</span>`).join('')}</div>`:''}
 ${files().length?`<label class="space">${T('核验主表与工作表','Primary source and sheet')}<select id="source">${choices()}</select></label>`:''}
 ${f?.rows?.length?mapping(f):p.files.length?info(T('文档已保留为上下文。请添加结构化原表，或打开论文工作区。','Documents provide context. Add a structured table or open PDF review.'),'warn'):''}`
}
function mapping(f){
 const r=f.rule;
 return `<details open><summary>${T('确认字段','Review columns')} · ${f.rows.length} ${T('行','rows')}</summary>
 <div class="scroll"><table><thead><tr>${f.columns.map((x,i)=>`<th>${H(x)}<select aria-label="${H(x)}" data-role="${i}">${['key','value','unit','skip'].map((v,j)=>opt(v,[T('条件','Key'),T('数值','Value'),T('单位','Unit'),T('忽略','Ignore')][j],i===r.value?'value':i===r.unit?'unit':r.keys.includes(i)?'key':'skip')).join('')}</select></th>`).join('')}</tr></thead><tbody>${f.rows.slice(0,3).map(row=>'<tr>'+row.map(x=>'<td>'+H(x)+'</td>').join('')+'</tr>').join('')}</tbody></table></div>
 ${f.columns.length>r.keys.length+Number(r.value>=0)+Number(r.unit!=null)?info(T('有列已忽略，请确认不会合并不同记录。','Ignored columns may merge distinct records.'),'warn'):''}<small>${T('保留所有区分记录的条件。首条数据编号 R1，忽略列不参与核验。','Keep all identity columns. R1 is the first data row. Ignored columns are excluded.')}</small><div class="row">${B('saveRule',T('保存字段模板','Save mapping'))}${B('useRule',T('套用已存模板','Reuse mapping'))}</div></details>`
}
function entry(home=false){
 return `<article><div class="spread"><h2>${T('检查我的报告','Check my report')}</h2>${tag(T('仅本机 · 无需密钥','Local · No API key'),'good')}</div>
 ${sourcePanel()}<div class="spread space"><label for="text">${T('报告原文','Original report')}</label>${B('word',T('导入报告 DOCX / PDF','Open DOCX / PDF'))}</div>
 <textarea id="text" rows="${home?4:7}" placeholder="${T('在这里粘贴 AI 报告，引用如 [R1]。没有引用也能查找记录。','Paste an AI report here. [R1] is optional for lookup.')}">${H(p.text)}</textarea>
 ${p.report?`<small>${H(p.report)}</small>`:''}<div class="spread space"><select id="mode" aria-label="Mode">${['check','suggest','auto'].map((x,i)=>opt(x,[T('只检查','Check only'),T('建议修正','Suggest edits'),T('自动修正（仅明确项）','Auto · exact evidence')][i],p.mode)).join('')}</select>${B('check',T('开始核验 →','Check report →'),'primary big')}</div>
 <small>${T('① 导入原表　② 确认字段与报告　③ 复核后下载。导入和历史保存在本浏览器，可在帮助中管理。','1 Add data   2 Confirm fields and report   3 Review and export. Checked projects stay in this browser.')}</small></article>`
}
function stories(){return [
 [T('研究报告','Research'),'Model A · v1','91%',T('测试集','Test'),T('验证集','Validation'),T('数值相同，评测集不同。','Equal scores, different datasets.')],
 [T('季度销售','Sales'),T('华东 · Q1','East · Q1'),T('120 万元','120 kUSD'),T('华东 · Q1','East · Q1'),T('华南 · Q2','South · Q2'),T('金额一样，地区和季度却错了。','Same amount, different region and quarter.')],
 [T('最终交付','Final output'),T('草稿 R1 → 最终 R2','Draft R1 → Final R2'),'72 ms','API v1','API v2',T('草稿合格，改写后仍须重查。','The draft passed. Check what actually ships.')]]}
function story(){
 const [name,title,num,r1,r2,msg]=stories()[scene],color=changed?'#15803d':'#dc2626';
 return `<article class="story"><div class="kicker">OmniAgent &nbsp; / &nbsp; Evidence Lab</div><h2>${T('数字正确，证据也对吗？','Right number. Right evidence?')}</h2><div class="row">${stories().map((s,i)=>B('scene:'+i,s[0],scene===i?'on':'')).join('')}</div>
 <div class="diagram"><article><small>${T('报告声明','Report claim')}</small><h3>${title}</h3><b class="metric">${num}</b>${tag(changed?'✓ R1':'× R2',changed?'good':'bad')}</article>
 <svg viewBox="0 0 64 180" aria-hidden="true"><path d="M0 90 C 35 90 25 ${changed?42:138} 64 ${changed?42:138}" fill="none" stroke="${color}" stroke-width="2.8"/><circle cx="0" cy="90" r="4" fill="${color}"/></svg>
 <div>${[r1,r2].map((v,i)=>`<div class="evidence ${changed===!i?(changed?'good':'bad'):'gray'}"><small>R${i+1}</small><br><b>${v}</b><br>${num}</div>`).join('')}</div></div>
 <p class="space">${changed?T('引用与来源一致。','Reference matches the source.'):msg}</p>
 <div class="row">${B('swap',changed?T('恢复错引','Reset'):T('改用 R1','Switch to R1'))}${B('try:'+scene,T('体验真实案例 →','Try the workflow →'),'primary')}</div><small>${T('构造示例 · 进入工作台后执行完整核验','Synthetic preview · Run the check in Studio')}</small></article>`
}
function home(){
 if(all.length && (p.r||(!p.files.length && !p.text)))return dashboard();
 return `<div class="spread"><div><div class="kicker">The Evidence Layer for AI Agents</div><h1>${T('用原始数据核验 AI 报告','Check AI reports against your data')}</h1></div>${link('/console',T('接入我的 Agent ↗','Connect my agent ↗'))}</div><section class="hero">${entry(true)}<div id="story">${story()}</div></section>`
}
const bad=e=>!['MATCH','MANUAL'].includes(e.status);
function counts(r){return r?`${r.verified} ${T('已核验','verified')} · ${r.human} ${T('人工','manual')} · ${r.pending} ${T('待处理','open')}${r.supported?' ('+r.supported+' '+T('仅找到支持记录','lookup only')+')':''} · ${r.unparsed.length} ${T('未覆盖','uncovered')}`:'—'}
function dashboard(){
 const results=all.filter(x=>x.r);
 return `<div class="spread"><h1>${T('欢迎回来','Welcome back')}</h1>${link('/console',T('切换到开发者模式 ↗','Developer console ↗'))}</div>
 <section class="stats">${[[T('最近项目','Projects'),all.length],[T('待处理与未覆盖','Open or uncovered'),results.reduce((n,x)=>n+x.r.pending+x.r.unparsed.length,0)],[T('全部自动通过','Fully verified'),results.filter(x=>x.r.complete).length]].map(([s,n])=>`<article>${s}<b>${n}</b></article>`).join('')}</section>
 <section class="row">${B('new',T('检查报告','Check report'),'primary')}${link('/batch',T('双表对比','Compare tables'))}${link('/paper',T('论文核验','PDF review'))}${B('go:templates',T('模板与案例','Templates'))}</section>
 <section class="grid"><article><h2>${T('最近项目','Recent projects')}</h2>${projects(all.slice(0,6))}</article><article><h2>${T('待处理问题','Open issues')}</h2>${projects(results.filter(x=>!x.r.complete).slice(0,6))}</article></section>`
}
function projects(xs){return xs.map(x=>`<button class="choice" data-act="open:${x.id}"><strong>${H(x.name)}</strong>　${tag(stamp(x.modified))}<br>${counts(x.r)}</button>`).join('')||info(T('暂无记录','No records yet'))}

function current(){return p.r?.entries[focus]}
function showReport(r){
 let pos=0,s='';const chars=Array.from(p.text);for(const [i,e] of r.entries.entries()){
  s+=H(chars.slice(pos,e.start).join(''))
  const t=e.revised,ref=/\[[^\]]*\]|【[^】]*】/g;
  let html=H(t).replace(ref,v=>`<button data-act="loc:${i}">${v}</button>`);
  s+=`<span data-point="${i}" class="${focus===i?'on':''}">${html}</span>`;pos=e.stop
 }
 return s+H(chars.slice(pos).join(''))
}
function facts(e){
 const f=src(),idx=e.row,keys=f.rule.keys;
 const fs=e.fields.map((a,j)=>({...a,state:a.state,label:a.column}));
 fs.push({label:T('引用','Reference'),claim:e.suggested_ref&&e.ref?T('已引 ','Cited ')+e.ref:e.ref,raw:e.suggested_ref?T('建议 ','Suggested ')+e.suggested_ref:e.row==null?'—':'R'+(e.row+1),state:!e.ref||idx==null?'MISSING':fs.some(x=>keys.includes(x.index)&&x.state!=='MATCH')?'DIFF':'MATCH'});
 if(f.rule.unit==null)fs.push({label:T('单位','Unit'),claim:e.unit||'—',raw:T('原表未提供','Not supplied'),state:e.unit_state});
 return `<div class="spread"><h2>${T('字段与证据','Fields & evidence')}</h2>${B('diff',only?T('所有字段','Show all'):T('仅看差异','Differences'))}</div>
 <small>${H(display(f))} · ${H(f.sha.slice(0,10))}</small>
 <div class="scroll"><table><tr><th>${T('核对项','Field')}</th><th>${T('声明','Claim')}</th><th>${T('来源','Source')}</th></tr>
 ${fs.filter(a=>!only||a.state!=='MATCH').map(a=>`<tr class="${a.state==='MATCH'?'good':a.state==='DIFF'?'bad':a.state==='MANUAL'?'manual':'warn'}"><td>${a.state==='MATCH'?'✓':a.state==='DIFF'?'×':a.state==='MANUAL'?'✎':'!'} ${H(a.label)}</td><td>${H(a.claim||'—')}</td><td>${H(a.raw??'—')}</td></tr>`).join('')}</table></div>
 ${e.unit_state==='UNRESOLVED'?info(T('原表没有单位，修正引用不会确认单位。','The source has no unit. Changing a citation cannot confirm it.'),'warn'):''}
 ${e.unit_state==='NOT_SPECIFIED'?info(T('核验所选字段，不含单位。','Unit excluded from this check.')):''}
 <details open><summary>${T('原表定位','Source rows')} · ${H(e.ref)}</summary><div class="scroll"><table><thead><tr><th>Ref</th>${f.columns.map(c=>'<th>'+H(c)+'</th>').join('')}</tr></thead><tbody>
 ${[...new Set([...e.rows,...e.dependencies.filter(d=>d.primary).map(d=>Number(d.ref.slice(1))-1)])].map(i=>`<tr id="rr${i}"><td>R${i+1}<br><small>L${f.lines?.[i]||i+2}</small></td>${f.rows[i].map((v,j)=>`<td data-at="${i}-${j}" class="${i===idx&&fs.some(a=>a.index===j&&a.state==='DIFF')?'bad':''}">${H(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>
 <details open><summary>${T('跨文件依据','Linked evidence')} · ${e.dependency_count}</summary>
 ${e.dependencies.map(d=>`<p>${tag(d.relation,d.relation==='CONFLICT'?'conflict':d.primary?'manual':'gray')} ${H(display(d))} · ${d.ref} · ${H(d.value+' '+d.unit)}</p>`).join('')||info(T('缺少匹配记录。','No matching record.'))}
 ${p.r.notes.map(n=>info(n.name+' · '+(n.missing?.join(', ')||T('文档仅供人工对照','Context only')))).join('')}
 ${p.files.filter(f=>f.text).map(f=>`<details><summary>${H(display(f))}</summary><pre>${H(f.text)}</pre></details>`).join('')}</details>`
}
function reviewPanel(e){
 const i=focus;
 return `<h2>${T('复核','Review')} · ${i+1}</h2>${state(e.status)} ${e.changed?tag(e.automatic?T('自动修正','Auto edit'):T('人工修正','Manual edit'),'manual'):''}
 <p class="space">${H(en?e.status.replaceAll('_',' '):e.reason)}</p>
 ${e.changed||e.suggestion?`<del>${H(e.original)}</del><br><ins>${H(e.changed?e.revised:e.suggestion)}</ins><br>`:''}
 ${p.mode==='check'?info(T('只检查模式。切换到建议修正可接受修改。','Check only. Switch to suggestions to apply changes.')):`<div class="row space">${e.suggestion&&!e.changed?B('accept',T('接受建议并复核','Apply and recheck'),'primary'):''}${undo.length?B('undo',T('↶ 撤销','↶ Undo')):''}</div>
 <label>${T('审阅人','Reviewer')}<input id="who" value="${H(e.reviewer||localStorage.oaName||'')}"></label>
 <label>${T('证据位置、选择理由或批注','Evidence location, reason or comment')}<textarea id="reason" rows="2">${H(e.note)}</textarea></label>
 ${p.files.some(f=>f.text)?`<label>${T('选取补充材料（人工依据）','Choose a supporting passage')}<select id="context"><option value="">—</option>${p.files.map((f,i)=>f.text?opt(i,display(f),e.context?.file):'').join('')}</select></label><label>${T('原文行号','Passage line')}<input id="contextLine" type="number" min="1" value="${e.context?.line||1}"></label>`:''}
 ${e.review_time?`<small>${H(stamp(e.review_time))} · ${H(e.reviewer)}</small>`:''}${e.context?`<blockquote>${H(e.context.name)} · L${e.context.line}<br>${H(e.context.text)}</blockquote>`:''}
 ${e.conflict?`<label><input type="checkbox" id="choose" ${e.resolved?'checked':''}> ${T('有依据地选用当前主表','Use primary source with reason')}</label>`:''}
 ${src().rule.unit==null?`<label>${T('外部材料明确给出的单位（可空）','Unit from external evidence (optional)')}<input id="unitProof" value="${H(e.unit)}"></label>`:''}
 <div class="row space">${B('attest',T('保存理由并重查','Save & recheck'))}${B('comment',T('添加批注','Comment'))}</div>`}
 ${p.comments.filter(c=>c.original===e.original).map(c=>`<p class="line">${H(c.who)} · ${stamp(c.time)}<br>${H(c.note)}</p>`).join('')}
 <small>${T('修订后独立复核','Fresh text check')} · ${H(e.recheck)}</small>`
}
function results(){
 const r=p.r;if(!r)return '';
 const list=r.entries.map((x,i)=>[x,i]).filter(([e])=>!filter||bad(e));
 if(filter&&!badSafe(current()))focus=list[0]?.[1]??0;
 const e=current();
 return `<section id="results"><div class="spread"><div><h1>${T('核验结果','Review results')}</h1>${tag(counts(r),r.complete?'good':'warn')}</div>
 <div class="row">${B('undo',T('↶ 撤销','↶ Undo'))}${B('copy',T('复制完整修订稿','Copy full revision'))}${B('bundle',T('下载修订报告包 ↓','Download report ZIP ↓'),'primary')}</div></div>
 ${info(r.complete?T('所有提取的声明均通过。','All extracted claims passed.'):T('部分内容未自动通过。下载包保留未覆盖内容与待审项，不代表整份通过。','Review required. Export retains open and uncovered content.'),r.complete?'good':'warn')}
 <div class="cols"><article><div class="spread"><h2>${T('声明','Claims')} · ${r.entries.length}</h2>${B('filter',filter?T('全部','All'):T('待处理','Open'))}</div>
 <div class="row">${B('prev','← K')}${B('next','J →')}<small>${T('定位异常','Issues')}</small></div><div class="itemlist">
 ${list.map(([v,i])=>`<button class="choice ${focus===i?'on':''}" data-act="item:${i}">${state(v.status)} <small>L${v.line}</small><br>${H(v.revised)}</button>`).join('')}
 ${r.unparsed.map(a=>`<p class="line">${state('NONE')} L${a.line}<br>${H(a.text)}</p>`).join('')}</div></article>
 <article><h2>${T('完整修订稿','Revised report')}</h2><div class="report">${showReport(r)}</div>
 <details><summary>${T('查看原文','Original text')}</summary><pre>${H(p.text)}</pre></details><div id="review" class="line">${e?reviewPanel(e):info(T('请添加条件明确的数值句。','Add a numeric statement with its conditions.'))}</div></article>
 <aside id="facts">${e?facts(e):state('NONE')}</aside></div>
 <p class="space">${T('下载包内含原始与修订 DOCX、修改记录 HTML、证据明细 XLSX 和 JSON。','Includes original and revised DOCX, HTML edit log, XLSX evidence and JSON.')}</p></section>`
}
const badSafe=e=>e&&bad(e);
function checking(){
 return `<div class="spread"><input id="name" aria-label="Project" placeholder="${T('项目名称','Project name')}" value="${H(p.name)}"><div class="row">${B('go:history',T('历史与批注','History'))}${link('/batch',T('对照两张表','Compare tables'))}${link('/paper',T('论文工作区','PDF review'))}</div></div>
 <section><details ${p.r?'':'open'} id="edit"><summary>${T('原始数据与字段设置','Source & field mapping')} · ${H(src()?display(src()):T('请导入','Add a file'))}</summary>${entry()}</details></section>${results()}`
}
function readForm(){
 if($('text'))p.text=$('text').value;
 if($('name'))p.name=$('name').value;
 if($('mode'))p.mode=$('mode').value
}
function payload(){return {source:src(),documentMap:p.files.map((_,i)=>i===p.primary?-1:i>p.primary?i-1:i),others:p.files.filter(x=>x!==src()),text:p.text,rule:src().rule,mode:p.mode,edits:p.edits,comments:p.comments}}
async function verify(push=true){
 if(!src()?.rows?.length||!p.text.trim())throw Error(T('请导入原始表格并输入报告。','Select a table and provide a report.'));
 const data=payload(),seq=++gen;
 const result=await api(data);if(seq!==gen)return;
 p.r=result;p.name=p.name.trim()||display(src());
 if(push){p.versions.unshift({time:now(),text:result.revised,summary:counts(result),codes:result.entries.map(e=>e.status),digest:result.digest});p.versions=p.versions.slice(0,30)}
 await persist();
 if(page!=='check')go('check');else render();
 requestAnimationFrame(()=>$('results')?.scrollIntoView({block:'start'}))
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
function navigateIssue(n){const ids=p.r.entries.flatMap((e,i)=>bad(e)?[i]:[]);if(!ids.length)return toast(T('没有待审声明','No open claims'));focus=n>0?(ids.find(i=>i>focus)??ids[0]):(ids.slice().reverse().find(i=>i<focus)??ids.at(-1));render();$('review')?.scrollIntoView({block:'nearest'})}
function highlight(i,scroll=false){
 const e=p.r?.entries[i];if(!e)return;
 $('facts').innerHTML=facts(e);
 const cell=document.querySelector(`[data-at="${e.row}-${src().rule.value}"]`);
 if(cell){cell.classList.add('focus');if(scroll)cell.scrollIntoView({block:'center'})}
}

async function upload(items,report=false){
 readForm();
 for(const file of items){
  if(!file||file.size>32*1024*1024)throw Error(T('文件过大','File too large'));
  if(report&&/\.docx$/i.test(file.name)){
   const text=(await api('document',file)).text;
   p.docx=file;p.report=file.name;p.text=text;invalidate()
  }else{
   const parsed=await api('intake',file);
   if(report){
    const t=parsed.map(x=>x.text).filter(Boolean).join('\n');
    if(!t.trim())throw Error(T('未提取到文本','No readable text'));
    p.docx=null;p.text=t;p.report=file.name;invalidate()
   }else{
    for(const f of parsed){
     if(f.rows.length)f.rule=keysAuto(f);p.files.push(f)
    }
    if(!src()?.rows.length)p.primary=files()[0]?.[0]??0;
    invalidate()
   }
  }
 }
 if(page!=='check')go('check');else render()
}
async function bundle(){
 const data=payload();
 if(p.docx){
  const b=await p.docx.arrayBuffer(),bytes=new Uint8Array(b);
  let s='';for(let n=0;n<bytes.length;n+=16384)s+=String.fromCharCode(...bytes.slice(n,n+16384));
  data.docx=btoa(s)
 }
 dl(await api({...data,action:'bundle'}),'OmniAgent-'+p.r.digest.slice(0,8)+'.zip')
}
function render(){
 head();$('view').innerHTML=({home,check:checking,history:historyView,tools:toolsView,templates:templateView,help:helpView}[page]||home)()
}
function route(){const k=location.hash.slice(1);pane(Object.hasOwn(navs(),k)?k:'home')}
async function act(cmd){
 const [a,b]=cmd.split(':');const i=Number(b);
 readForm();
 switch(a){
 case 'go':go(b);return;
 case 'lang':en=!en;localStorage.oaDeskLang=en?'en':'zh';break;
 case 'new':reset();go('check');return;
 case 'pick':$('pick').click();return;
 case 'word':$('word').click();return;
 case 'remove':p.files.splice(i,1);p.primary=files()[0]?.[0]??0;invalidate();break;
 case 'scene':scene=i;changed=false;$('story').innerHTML=story();return;
 case 'swap':changed=!changed;$('story').innerHTML=story();return;
 case 'try':return loadExample(i);
 case 'check':return verify();
 case 'next':return navigateIssue(1);
 case 'prev':return navigateIssue(-1);
 case 'accept':case 'attest':case 'comment':return alter(a);
 case 'undo':
  if(undo.length)p.edits=undo.pop();
  else if(p.mode==='auto'||Object.keys(p.edits).length){p.mode='suggest';p.edits={}}
  else return toast(T('没有修订','No edits'));
  return verify();
 case 'filter':filter=!filter;break;
 case 'diff':only=!only;break;
 case 'copy':await navigator.clipboard.writeText(p.r.revised);return toast(T('已复制完整修订稿','Revision copied'));
 case 'bundle':return bundle();
 case 'item':case 'loc':focus=i;filter=false;render();highlight(i,a==='loc');if(a==='item')$('review').scrollIntoView({block:'nearest'});return;
 case 'open':{const x=all.find(x=>x.id===b);if(!x)return;reset();p=copy(x);go('check');return}
 default:return more(a,b)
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
  p.text=ev.target.value;p.docx=null;p.report='';invalidate();$('results')?.remove()
 }
 if(ev.target.id==='name')p.name=ev.target.value;
});
document.addEventListener('change',ev=>run(async()=>{
 const x=ev.target;
 if(x.id==='pick'||x.id==='word'){const items=[...x.files];x.value='';if(items.length)await locked(()=>upload(items,x.id==='word'));return}
 if(x.id==='source'){p.primary=Number(x.value);invalidate();render()}
 if(x.id==='mode'){p.mode=x.value;p.edits={};undo=[];if(p.r)await locked(()=>verify());return}
 if(x.dataset.role!=null){
  const vals=[...document.querySelectorAll('[data-role]')].map(x=>x.value);
  if(['unit','value'].includes(x.value))vals.forEach((v,j)=>{if(j!==Number(x.dataset.role)&&v===x.value)vals[j]='skip'});
  src().rule={keys:vals.flatMap((v,i)=>v==='key'?[i]:[]),unit:vals.includes('unit')?vals.indexOf('unit'):null,value:vals.indexOf('value')};invalidate();render()
 }
 if(x.id==='share')await importShare(x)
}));
for(const event of ['dragover','drop','dragleave'])document.addEventListener(event,ev=>{
 if(!ev.dataTransfer?.types.includes('Files'))return;
 ev.preventDefault();$('drop')?.classList.toggle('drag',event==='dragover');
 if(event==='drop'){const items=[...ev.dataTransfer.files];run(()=>locked(async()=>{
 for(const file of items)await upload([file],!!ev.target.closest('#text')||/\.docx$/i.test(file.name)&&(!p.text||!!ev.target.closest('#text')))
 }))}
});
addEventListener('hashchange',route);
addEventListener('DOMContentLoaded',()=>run(async()=>{
 templates=await (await fetch('/templates.json')).json();all=(await dbop('getAll')).sort((a,b)=>b.modified.localeCompare(a.modified));route()
}));
