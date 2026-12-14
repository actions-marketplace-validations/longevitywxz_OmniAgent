'use strict';
const paths={
 home:'M3 10 12 3l9 7v11H3z M9 21v-7h6v7',history:'M3 6h7l2 3h9v11H3z M3 9h9',issues:'M12 9v4m0 4h.01M12 2 1.8 21h20.4z',reports:'M5 3h11l4 4v14H5z M15 3v5h5M9 12h7M9 16h6',
 batch:'M3 4h18v16H3z M3 10h18M10 10v10M16 10v10',tools:'M5 2h14v20H5z M8 6h8v3H8zM9 13h.2m5.8 0h.2M9 17h.2m5.8 0h.2',
 internal:'M6 3h12v8M6 3v18h8M9 7h6M9 11h3M14 16l2 2 5-6',templates:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 evidence:'M4 6h16v15H4zM2 3h20v4H2z M9 11h6',updates:'M21 12a9 9 0 1 1-3-6M18 2v5h-5M12 7v6l4 2',
 help:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2M12 17h.01',
 developer:'m8 6-6 6 6 6m8-12 6 6-6 6M14 3l-4 18',settings:'M3 6h12m4 0h2M3 12h3m4 0h11M3 18h10m4 0h4M15 4h4v4h-4zM6 10h4v4H6zM13 16h4v4h-4z',
 check:'M5 3h14v18H5zM8 9h7M8 14l3 3 6-7',menu:'M4 6h16M4 12h16M4 18h16',plus:'M4 12h16M12 4v16',upload:'M12 16V3M6 9l6-6 6 6M4 15v6h16v-6'
};
const icon=k=>`<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[k]}"/></svg>`;
let guide=0, collapsed=localStorage.oaRail==='1', drawer=false, issueType='',sortRisk=false;
const navs=()=>({home:T('工作台','Workspace'),history:T('我的项目','Projects'),issues:T('问题中心','Issues'),reports:T('报告中心','Reports'),check:T('核验报告','Check report'),batch:T('表格对照','Compare tables'),tools:T('计算复核','Calculations'),internal:T('内部一致性','Consistency'),templates:T('模板与案例','Templates'),evidence:T('证据库','Evidence'),updates:T('定期检查','Recheck'),developer:T('开发者中心','Developer'),help:T('帮助中心','Help'),settings:T('设置','Settings')});
const categories=e=>/VALUE|UNIT/.test(e.status)?'value':/CITATION|SUPPORTED/.test(e.status)?'cite':/CONFLICT/.test(e.status)?'conflict':bad(e)?'review':'done';
const rowProblems=r=>(r?.insights?.calculations||[]).filter(x=>x.status!=='MATCH'&&!x.problem_id).length+(r?.insights?.conflicts||[]).length;
const pending=x=>x.r?x.r.unresolved_count??(x.r.pending+rowProblems(x.r)+x.r.unparsed.length):0;
const drawerLink=(k,label)=>`<a href="${k==='batch'?'/batch':k==='developer'?'/console':'#'+k}" title="${label}" aria-label="${label}" class="${page===k?'active':''}">${icon(k)}<span>${label}</span>${k==='issues'&&all.some(pending)?'<b>'+all.reduce((n,x)=>n+pending(x),0)+'</b>':''}</a>`;
function head(){
 document.documentElement.lang=en?'en':'zh-CN';
 const items=navs(),fold=collapsed||(page==='check'&&!!p.r&&!drawer);
 document.body.classList.toggle('compact',fold);
 document.body.classList.toggle('drawer',drawer);
 $('rail').innerHTML=`<a class="brand" href="#home"><img src="/mark.svg" alt="OmniAgent"><span>OmniAgent</span></a>
 <button type="button" data-act="${page==='check'&&p.r&&!drawer?'go:home':'new'}" class="primary"  title="${T('新建核验','New check')}">${icon('plus')}<span>${T('新建核验','New check')}</span></button>
 <nav>${['home','history','batch','issues','reports','templates'].map(k=>drawerLink(k,items[k])).join('')}
 <details ${['settings','internal','help','updates','tools','evidence'].includes(page)?'open':''}><summary title="${T('更多','More')}">••• <span>${T('更多工具','More tools')}</span></summary>${['tools','internal','evidence','updates','help','settings','developer'].map(k=>drawerLink(k,items[k])).join('')}</details></nav>`;
 $('head').innerHTML=`<div><div class="row"><button type="button" class="quiet" data-act="rail" aria-label="${T('切换侧栏','Toggle navigation')}">${icon('menu')}</button><b>${items[page]}</b>${page==='check'&&p.r?'<a class="homejump" href="#home">OmniAgent</a>':''}${page!=='home'&&p.name?'<small class="crumb"> / '+H(p.name)+'</small>':''}</div><div class="row"><a class="devjump" href="/console">${T("开发者","Developer")} ↗</a>${page==='check'&&p.r?B('new',T('新建','New'),'quiet'):''}<small class="online">● ${T('本机运行','Local')}</small>${B('lang',en?'中文':'EN','quiet')}${B('go:help',T('帮助','Help'),'quiet')}</div></div>`
}
function home(){
 if(all.length||localStorage.oaFirstDone)return dashboard();
 return `<section class="start"><div class="intro"><p class="eyebrow">OmniAgent Studio</p>
 <h1>${T('核对 AI 报告里的数字和引用','Check the numbers behind your report')}</h1>
 <p>${T('对照原始表格，找出错误数值和错引，逐句修订后导出 Word。','Trace figures back to your table, correct issues and export a revised Word file.')}</p>
 <div class="row">${B('tour',T('用示例试一次 →','Try a guided example →'),'primary big')}${B('new',T('检查自己的文件','Check my files'))}<a href="/console">${T('接入我的 Agent ↗','Connect an agent ↗')}</a></div></div>
 <div class="sample"><div class="spread"><strong>${T('季度销售报告','Quarterly sales')}</strong>${tag(T('构造示例','Sample'))}</div><div class="paperline">${T('华南一季度销售额为','South · Q1 sales ')}<del>90</del> <ins>80</ins> ${T('万元','kUSD')}</div><p>${icon('check')}${T('原表 C3 · 华南 · 一季度','C3 · South · Q1')}</p></div></section>
 <section class="initial">${entry(true)}</section>`
}
function dashboard(){
 const results=all.filter(x=>x.r);
 return `<div class="spread"><div><h1>${T('欢迎回来','Welcome back')}</h1><p>${T('继续上次工作，或开始新的核验。','Continue your review or start a new check.')}</p></div>${B('tour',T('重看引导','Replay tour'))}</div>
 <div class="three actions">${[['check','new',T('核验一份报告','Check a report'),'Excel + Word'],['batch','batch',T('对照两份数据','Compare tables'),'CSV · Excel'],['tools','go:tools',T('复核计算结果','Verify calculations'),T('增长率、总和、比例','Growth, totals, ratios')]].map(([k,c,n,d])=>`<button data-act="${c}">${icon(k)}<span>${n}<small>${d}</small></span>→</button>`).join('')}</div>
 ${seriesLinks(results[0])}
 <section class="grid"><article><div class="spread"><h2>${T('继续上次工作','Recent projects')}</h2>${B('go:history',T('全部项目','All projects'),'quiet')}</div>${projects(all.slice(0,6))}</article>
 <article><h2>${T('待处理','Open items')} · ${all.reduce((n,x)=>n+pending(x),0)}</h2>${projects(results.filter(pending).slice(0,5))}${B('go:issues',T('查看问题中心','Review all issues'))}</article></section>`
}
function tour(){
 const captions=[T('先看原始数据','See the source'),T('阅读 AI 报告','Read the draft'),T('检查数字和引用','Verify the draft'),T('对照依据，逐项修改','Review each issue'),T('第一次核验完成','Review complete')];
 return `<div class="tour"><div class="spread"><strong>${guide} / 5　${captions[guide-1]}</strong>${B('exitTour',T('退出引导','Exit tour'),'quiet')}</div>
 ${guide===1?mapping(src(),true):guide===2?`<div class="report">${H(p.text)}</div>${info(T('这里藏着一处错引和一处错误金额。','Find a wrong citation and an incorrect amount.'))}`:guide===3?H(p.text):guide===4?H(tourHint()):T('新客户带来增长的归因仍缺依据。现在可以导出，或检查自己的文件。','The cause of growth still needs evidence. Export or check your own document.')}
 <div class="row space">${guide<4?B('tourNext',guide===3?T('开始核验 →','Verify →'):T('下一步 →','Next →'),'primary'):guide===5?B('new',T('现在检查我的报告','Check my report'),'primary'):''}</div></div>`
}
function projects(xs){return xs.map(x=>`<button class="choice" data-act="open:${H(x.id)}"><strong>${H(x.name)}</strong>　${tag(stamp(x.modified))}<br>${x.r&&x.r.engine!==deskBuild?T('旧版记录 · 打开后重新核验','Previous release · recheck on open'):counts(x.r)}</button>`).join('')||info(T('尚无记录','No records yet'))}
function hub(){
 const group=all.filter(x=>x.r),items=group.flatMap(x=>x.r.entries.filter(bad));
 const names={value:T('数值或单位','Value or unit'),cite:T('引用','References'),conflict:T('来源冲突','Conflicts'),review:T('需人工复核','Review')};
 if(page==='issues')return `<h1>${T('问题中心','Issue center')}</h1><p>${group.filter(pending).length} ${T('份报告待处理，未覆盖片段单独列出。','reports need attention. Uncovered text is listed separately.')}</p>
 <div class="row">${Object.entries(names).map(([k,v])=>tag(v+' · '+items.filter(x=>categories(x)===k).length,k==='value'?'bad':'warn')).join('')}${tag(T('计算与一致性','Derived & internal')+' · '+group.reduce((n,x)=>n+rowProblems(x.r),0))}${tag(T('范围变化','Scope changes')+' · '+group.filter(x=>x.r.scopeGap).length,'warn')}</div>
 ${group.filter(pending).map(x=>`<article class="space"><div class="spread"><h2>${H(x.name)}</h2>${B('open:'+x.id,T('继续核验','Resume'))}</div>${scopeLink(x)}${x.r.entries.map((e,i)=>bad(e)?`<button class="choice" data-act="jump:${x.id}:${i}">${state(e.status)} ${H(e.revised)}</button>`:'').join('')}${x.r.unparsed.map(z=>`<p>${state('NONE')} ${H(z.text)}</p>`).join('')}${insightsView(x.r.insights)}</article>`).join('')||info(T('暂无待处理项目。','No pending projects.'))}`;
 if(page==='reports')return `<h1>${T('报告中心','Reports')}</h1><p>${T('下载记录保存在当前浏览器。可重新生成当前版本的报告。','Local export history. Reopen to export the current version.')}</p>${group.map(x=>`<article class="space"><h2>${H(x.name)}</h2><p>${H(summaryText(x.r))}</p>${(x.exports||[]).map(v=>`<p>${stamp(v.time)} · ${H(v.format)} · ${H(v.digest.slice(0,8))}</p>`).join('')}${B('deliveryPreview:'+x.id,T('交付预览','Delivery preview'),'primary')} ${B('open:'+x.id,T('查看与导出','Open & export'))} ${B('compare:'+x.id,T('比较版本','Compare'))}</article>`).join('')||projects([])}`;
 if(page==='evidence'||page==='updates')return `<h1>${navs()[page]}</h1><p>${T('浏览器不在后台读取文件。选择新版本后会对上次修订稿重新核验，保留旧版本及变化。','No background file access. Choose an updated source to recheck the last revision.')}</p>
 ${page==='updates'?link('https://github.com/longevitywxz/OmniAgent/blob/main/docs/schedule.md',T('日、周、月批量命令与设置','Daily, weekly and monthly CLI')):''}
 ${group.map(x=>`<article class="space"><div class="spread"><h2>${H(x.name)}</h2>${B('update:'+x.id,T('更新主表并复核','Replace & recheck'))}</div>${x.files.map((f,i)=>`<div class="spread line"><span>${H(display(f))} · ${f.rows.length} ${T('行','rows')}<br><small>SHA256 ${H(f.sha)}</small></span>${f.rows.length?B('reuse:'+x.id+':'+i,T('用于新报告','Reuse')):''}</div>`).join('')}${x.versions.map(v=>`<small>${stamp(v.time)} · ${H(v.source?.slice(0,12)||'—')} · ${H(v.summary)}</small><br>`).join('')}</article>`).join('')||projects([])}`;
 if(page==='internal')return `<h1>${T('仅检查文档内部一致性','Internal consistency')}</h1><p>${T('不需要原始表格。检查同一指标是否有多种数值，不能证明报告真实。','Compare repeated metrics without a source. Consistency does not establish accuracy.')}</p>
 <article>${B('internalFile',T('导入 Word、PDF 或文本','Open DOCX, PDF or text'))}<textarea class="space" rows="8" id="inside">${H(inside)}</textarea><div class="row">${B('insideCheck',T('检查内部一致性','Check consistency'),'primary')}${B('insideDemo',T('载入示例','Use sample'))}</div><div id="insideResult"></div></article>`;
 if(page==='settings')return `<h1>${navs()[page]}</h1><article><p>${T('工作台默认本机核验，无需模型。项目、原文与批注保存在此浏览器，管理项目可逐项删除。','Local checks need no model. Delete stored projects from Projects.')}</p><div class="row">${B('lang',en?'中文':'English')}${B('rail',T('折叠或展开侧栏','Toggle sidebar'))}${B('go:history',T('管理项目','Manage projects'))}${link('/workspace#dashboard',T('经典工作台与可选本地模型','Classic workspace & optional local models'))}</div><label class="space"><input type="checkbox" id="autoNext" ${localStorage.oaNext==='1'?'checked':''}> ${T('接受建议后自动处理下一项','Advance after applying a suggestion')}</label></article>`;
 return ''
}
let inside='',replaceId='',importInside=false;

function claimSnapshot(e,r){
 return {identity:statementIdentity(e,r),metric:e.metric,value:e.actual,ref:e.ref,expect:e.expected,row:e.row,status:e.status,text:e.revised,links:dependencyKey(e,r)}
}
function versionRecord(r){
 return {time:now(),text:r.revised,summary:counts(r),codes:r.entries.map(e=>e.status),digest:r.digest,source:src().sha,fields:r.entries.map(e=>claimSnapshot(e,r))}
}
function currentImpact(x){
 // The affected indices belong to the source change. Use the latest checked text and status,
 // including after an undo or reopening a project. Keep the original comparison untouched.
 return x.impact.rows.map(row=>{
  const entry=x.r.entries[row.i];
  return {...row,v:entry?claimSnapshot(entry,x.r):null}
 })
}
function changeRows(x,y){
 const a=x.fields||[],b=y.fields||[];
 if(!a.length&&!b.length)return [];
 return Array.from({length:Math.max(a.length,b.length)},(_,i)=>{
  const old=a[i],v=b[i];
  const changes=!old?[T('新增','Added')]:!v?[T('移除','Removed')]:[
   ...(old.value!==v.value?[T('数值','Value')]:[]),...(old.metric!==v.metric?[T('指标','Metric')]:[]),
   ...(old.ref!==v.ref?[T('引用','Citation')]:[]),...(old.expect!==v.expect||old.row!==v.row?[T('证据','Source')]:[]),
   ...(old.links&&v.links&&old.links!==v.links?[T('依赖变化','Dependency')]:[]),...(old.status!==v.status?[T('判定','Decision')]:[]),...(old.text!==v.text&&old.ref===v.ref&&old.value===v.value?[T('原文','Text')]:[])];
  return {i,old,v,changes}
 })
}
function versionTable(rows,paired=false){
 const show=x=>x?H(x.text)+'<br><small>'+H(x.metric)+' · '+H(x.ref||'—')+' · '+H(x.expect??'—')+'</small>':'—';
 return `<small>${paired?T('本期为新稿，按唯一条件、指标和计算类型对照。旧稿缺项及歧义不自动配对。','New draft. Only unique keys and metrics are paired. Review omissions and ambiguities.'):T('按声明顺序对照。若有增删或换序，请核对原文。','Compared in statement order. Check insertions and reordered text.')}</small><div class="scroll"><table><tr><th>${T('变化','Change')}</th><th>${T('原版本','Before')}</th><th>${T('新版本','After')}</th><th>${T('当前判定','After check')}</th></tr>${rows.map(x=>`<tr><td>${H(x.changes.join(' / ')||T('未变','Unchanged'))}</td><td>${show(x.old)}</td><td>${show(x.v)}</td><td>${x.v?state(x.v.status):'—'}</td></tr>`).join('')}</table></div>`
}
function impactView(){
 const x=p.impact;
 return `<details class="notice warn"><summary>${x.paired?T('本期变化 · 新稿对照','Changes · new report'):T('本期变化 · 原表已更新，受影响的声明','Changes · affected statements')} · ${x.rows.length}</summary>${changeDetails(p)}</details>`
}
async function replaceSource(file){
 const x=all.find(v=>v.id===replaceId);
 if(!x?.r)throw Error('Select a project / 请选择项目');
 const f=await readReplacement(x,file),old=x.files[x.primary];
 if(f.sha===old.sha)return toast(T('文件内容没有变化。','File unchanged.'));
 if(x.r.engine!==deskBuild||!x.r.inventory){await resumeProject(x);return toast(T('已先复核旧版项目，请重新选择更新文件。','Project rechecked. Choose the new source again.'))}
 const base=await wordForNext(x,f);
 if(base)return applySource(x,f,base)
}
async function readReplacement(x,file){
 const old=x.files[x.primary];
 const sources=(await api('source',file)).filter(f=>f.rows.length&&raw(f.columns)===raw(old.columns));
 const f=sources.find(y=>y.sheet===old.sheet)||(!old.sheet&&sources.length===1?sources[0]:null);
 if(!f)throw Error(T('工作表名称或字段已变，请新建项目确认列。','Sheet or columns changed. Start a new project and review columns.'));
 return f
}
async function applySource(x,f,base){
 const prev=p,old=x.files[x.primary];
 try{
  reset();p=copy(x);const before=versionRecord(p.r);
  f.rule=copy(old.rule);p.files[p.primary]=f;
  // Keep the original project, its evidence and notes available for audit.
  p.id=crypto.randomUUID();p.exports=[];p.name=base.name||x.name.replace(/ · [a-f0-9]{6}$/, '')+' · '+f.sha.slice(0,6);
  p.firstWord=base.paired?null:x.firstWord||x.docx||null;
  p.docx=base.file;
  p.report=p.docx?.name||'';
  p.parentProject=x.id;
  p.priorInventory=base.paired?x.r.inventory:x.priorInventory;
  if(base.paired)p.inventoryText={claims:x.r.entries.map(e=>e.revised),uncovered:x.r.unparsed.map(u=>u.text)};
  p.text=base.text??x.r.revised;p.comments=[];p.proofs=[];p.mode='suggest';invalidate();
  const result=await api(payload());
  const after=versionRecord(result);
  const rows=base.paired?alignDrafts(before,after):changeRows(before,after).filter(z=>z.changes.length);
  p.impact={before:old.sha,after:f.sha,priorDigest:before.digest,paired:!!base.paired,notes:previousNotes(x),word:base.mode,rows};
  p.r=result;focus=firstOpen(result);p.versions.unshift(versionRecord(result));p.versions=p.versions.slice(0,30);
  await persist();go('check')
 }catch(err){p=prev;render();throw err}
}
function rankSheets(){
 const candidates=files().map(([i,f])=>{
  const score=f.columns.filter(k=>p.text.includes(k)).length*3+f.rule.keys.reduce((a,j)=>a+(f.rows.slice(0,500).some(row=>row[j]&&p.text.includes(row[j]))?1:0),0);
  return [i,score]
 }).sort((a,b)=>b[1]-a[1]);
 if(!p.pinned&&candidates.length>1&&candidates[0][1]>candidates[1][1])p.primary=candidates[0][0]
}
async function extraAction(a,b,c){
 const open=()=>{const x=all.find(z=>z.id===b);if(!x)throw Error('Project not found');reset();p=copy(x)};
 switch(a){
 case 'rail':
  if(innerWidth<=950){drawer=!drawer}
  else if(page==='check'&&p.r){drawer=!drawer;collapsed=false}
  else{collapsed=!collapsed;localStorage.oaRail=collapsed?'1':'0'}
  head();return;
 case 'batch':location.href='/batch';return;
 case 'tour':reset();await loadExample(1,true);guide=1;go('check');break;
 case 'tourNext':guide++;if(guide===4)return verify();break;
 case 'exitTour':guide=0;localStorage.oaFirstDone='1';go('home');return;
 case 'confirmFields':p.pinned=true;p.fieldsOK=true;openMap=false;$('fieldEdit').open=false;$('text').focus();return;
 case 'step':if(+b<2){$('edit').open=true;$(+b?'source':'drop')?.focus();$('edit').scrollIntoView()}else if(+b===2)$('results').scrollIntoView();else $('format').focus();return;
 case 'skip':return stepReview(1);
 case 'advance':{const was=focus;await alter('accept');if(guide===5||!p.r)return;focus=was;return stepReview(1,true)}
 case 'risk':sortRisk=!sortRisk;break;
 case 'batchEdit':return batchDialog();
 case 'applyBatch':return applyBatch();
 case 'cancel':$('modal').close();return;
 case 'summary':await navigator.clipboard.writeText(summaryText(p.r));return toast(T('已复制摘要','Summary copied'));
 case 'internalFile':importInside=true;$('word').click();return;
 case 'insideDemo':inside='摘要写准确率为92.3%。\n正文写准确率为93.2%。\n表格写准确率为92.3%。';render();return;
 case 'insideCheck':
  inside=$('inside').value;if(!inside.trim())throw Error(T('请先导入报告或粘贴文字。','Add text to check.'));
  $('insideResult').innerHTML=insightsView(await api({action:'internal',text:inside}),true);return;
 case 'jump':open();if(p.r.engine!==deskBuild)return resumeProject(p);focus=Number(c);go('check');return;
 case 'compare':open();go('history');return;
 case 'reuse':{const f=all.find(x=>x.id===b)?.files[+c];if(!f)return;reset();p.files=[copy(f)];go('check');return}
 case 'update':replaceId=b;$('replaceSource').click();return;
 case 'inherit':case 'inheritAll':case 'inheritOff':{
  const before=copy(p),ex=new Set(p.excludeContext||[]);
  if(a==='inherit'){if(ex.has(focus))ex.delete(focus);else ex.add(focus);p.excludeContext=[...ex]}
  else{p.contextMode=a==='inheritAll'?'auto':'off';p.excludeContext=[]}
  p.edits={};p.mode='suggest';
  try{await verify();undo=[]}catch(err){p=before;render();throw err}return}
 default:return more(a,b)
 }
 render()
}
