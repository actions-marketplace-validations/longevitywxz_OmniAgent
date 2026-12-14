'use strict';
let affectedOnly=false;
function needsConfirmation(file){
 const cols=metrics(file.rule).map(i=>file.columns[i].toLowerCase());
 return cols.filter(c=>/营收|收入|销售额|revenue|sales|income/.test(c)).length>1;
}
function firstOpen(r){
 const direct=r.entries.findIndex(e=>e.status==='RELATION_MISMATCH');
 const i=direct>=0?direct:r.entries.findIndex(bad);
 return i!==-1?i:r.unparsed.length?r.entries.length:0
}
function calcFor(e,r=p.r){
 return (r.insights?.calculations||[]).find(x=>x.problem_id&&x.problem_id===e.problem_id)
}
function dependencyKey(e,r){
 const c=calcFor(e,r);
 return raw([(e.dependencies||[]).map(d=>[d.ref,d.cell,d.value,d.unit,d.formula,d.relation]),c?.formula,c?.result,c?.refs,c?.status,c?.evidence?.map?.(x=>[x.row,x.ref,x.value,x.unit,x.cell,x.conditions,x.weight])]);
}
function stepReview(n,after=false){
 if(!p.r)return;
 const r=p.r, ids=visibleEntries(r).filter(([e])=>bad(e)).map(([,i])=>i);
 if(!affectedOnly&&!issueType)r.unparsed.forEach((_,j)=>ids.push(r.entries.length+j));
 if(!ids.length){
  if(after){filter=false;issueType='';render();return}
  return toast(T('当前范围没有下一项。','No further items in this view.'))
 }
 focus=n>0?(ids.find(i=>i>focus)??ids[0]):(ids.filter(i=>i<focus).at(-1)??ids.at(-1));
 render();centerActive();document.querySelector('.tasks .on')?.scrollIntoView({block:'nearest'});
}
function gapReason(x){
 if(/原因|来自|由于|贡献|because|due to|driven by/i.test(x.text))
  return T('请补充归因分析、对照期间与来源位置。仅凭销售额不能判断原因。','Add an attribution analysis, comparison period and source. Totals alone cannot establish a cause.');
 if(/\d/.test(x.text))return T('请提供能定位对象、期间、数值和单位的原始记录。','Add a source with entity, period, figure and unit.');
 return T('请提供判断标准及对应材料的位置。此句尚未经系统证实。','Specify the criterion and evidence location. This sentence remains unverified.')
}
function gapPanel(g,j){
 const saved=p.proofs?.[j];
 return `<h2>${T('补充依据','Add evidence')} · L${g.line}</h2><blockquote>${H(g.text)}</blockquote><p>${gapReason(g)}</p>
 <label>${T('审阅人','Reviewer')}<input id="gapWho" value="${H(saved?.who||localStorage.oaName||'')}"></label>
 <label>${T('证据位置和核对说明','Evidence location and notes')}<textarea rows="2" id="gapNote">${H(saved?.note)}</textarea></label>
 <input type="file" id="gapFile" aria-label="${T('补充材料','Attachment')}">
 ${saved?`<p>${H(saved.who)} · ${stamp(saved.time)} · ${H(saved.filename)} ${H(saved.sha?.slice(0,12))}</p>`:''}
 <small>${T('附件只记录文件名与摘要。人工说明与自动核验分开保存。','Only the filename and checksum are retained. Manual notes are separate from verification.')}</small>`
}
async function focusAction(a,b){
 if(a==='focusGap'){
  const j=focus-p.r.entries.length,x=p.r.unparsed[j];
  if(!x||!$('gapWho'))return;
  const who=$('gapWho').value.trim(),note=$('gapNote').value.trim(),file=$('gapFile').files[0];
  if(!who||!note)throw Error(T('请填写审阅人和证据位置。','Enter a reviewer and evidence location.'));
  if(file&&file.size>32*1024*1024)throw Error(T('附件上限 32 MiB','Attachment limit 32 MiB'));
  const sha=file?Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),v=>v.toString(16).padStart(2,'0')).join(''):p.proofs?.[j]?.sha;
  p.proofs??=[];p.proofs[j]={who,note,sha,filename:file?.name||p.proofs[j]?.filename,time:now(),text:x.text,line:x.line};
  await persist();render();return toast(T('已保存人工说明。此句仍标为未覆盖。','Manual note saved. Still uncovered.'))
 }
 if(a==='focusList'){
  const r=p.r;
  return saveJSON({schema:1,project:p.name,source:display(src()),sha256:src().sha,report:r.digest,
   automatic:r.verified,manual:r.human,pending:pending(p),pending_entries:r.pending,scope_gap:r.scopeGap||null,uncovered:r.unparsed.map((g,j)=>({...g,needed:gapReason(g),manualNote:p.proofs?.[j]||null,verified:false})),
   findings:r.entries.map(e=>({line:e.line,original:e.original,revised:e.revised,decision:e.status,evidence:e.dependencies,reason:e.reason,reviewer:e.reviewer,note:e.note})),
   calculations:r.insights?.calculations,conflicts:r.insights?.conflicts,comments:p.comments
  },'OmniAgent-review-'+r.digest.slice(0,8)+'.json')
 }
 if(a==='focusImpact'){affectedOnly=!affectedOnly;filter=false;issueType='';render();return}
 if(a==='focusEdit'){$('edit').open=true;$('edit').scrollIntoView();return}
 if(a==='focusNotes'){const box=$('manualBox');if(box){box.open=true;box.scrollIntoView({block:'nearest'});$('who')?.focus()}return}
}
function facts(e){
 const f=src(),c=calcFor(e),ref=e.ref||'',i=e.value_col??f.rule.value;
 if(c)return `<h2>${T('复算依据','Calculation')}</h2>${insightsView({calculations:[c]})}<details><summary>${T('原始数据','Source records')}</summary>${detailedFacts(e)}</details>`;
 const cited=Number(ref.slice(1))-1,goal=e.suggested_ref?Number(e.suggested_ref.slice(1))-1:e.row;
 const seen=new Set();
 for(const j of [cited,goal,e.row,...e.rows])if(j!=null&&f.rows[j])for(let k=j-1;k<=j+1;k++)if(f.rows[k])seen.add(k);
 const rows=[...seen].sort((a,b)=>a-b).slice(0,20);
 const keyDiff=new Set(e.fields.filter(x=>x.state==='DIFF').map(x=>x.index));
 const map=rows.length?`<div class="scroll sheet"><table><thead><tr><th></th>${f.columns.map(k=>`<th>${H(k)}</th>`).join('')}</tr></thead><tbody>${rows.map(j=>`<tr class="${j===goal?'expected':j===cited?'cited':''}"><th>R${j+1}</th>${f.rows[j].map((v,k)=>`<td data-at="${j}-${k}" class="${(j===cited||j===goal)&&(keyDiff.has(k)||(!keyDiff.size&&k===i))?'selectedCell':''}">${H(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`:'';
 const location=j=>`R${j+1} · ${T('第 ','row ')}${f.lines?.[j]??j+2}${T(' 行','')} · ${cellLabel(f,j,i)}`;
 return `<div class="spread"><strong>${H(f.name)}</strong><small>${H(f.sheet||'')}</small></div>${map}
 <div class="row">${cited>=0&&f.rows[cited]&&cited!==goal?tag(T('原引 ','Cited ')+location(cited),'bad'):''}${goal!=null&&f.rows[goal]?tag(T('依据 ','Source ')+location(goal),'good'):''}</div>
 <p class="why">${H(cited>=0&&goal!=null&&f.rows[cited]&&f.rows[goal]&&cited!==goal&&f.rows[cited][i]===f.rows[goal][i]?T('两条记录的数值相同，请核对高亮的条件列。','Both rows have the same number. Check the highlighted keys.'):T('R 编号从第一条数据开始，单元格坐标包含表头。','R labels count data rows. Cell addresses include the header.'))}</p><details class="moreEvidence"><summary>${T('字段、相邻记录及跨文件依据','Fields, adjacent rows & sources')}</summary>${detailedFacts(e).replaceAll('data-at=','data-field=')}</details>`
}
function reviewTop(e){
 const c=calcFor(e);
 return `<div class="row">${state(e.status)}<strong>${H(claimLabel(e))}</strong></div>
 <p>${H(explain(e))}</p>
 ${e.preview_deferred?info(T('此项等待修改预演。处理完前面的建议后，系统会再次核验。','Preview pending. Resolve earlier suggestions to recheck this claim.')):''}${e.semantic?`<small class="semantic">${H([e.semantic.base_period,e.semantic.current_period].filter(Boolean).map(periodLabel).join(' → '))}　${e.semantic.polarity==='negative'?T('否定表达','Negated'):e.semantic.qualification?H(e.semantic.qualification):T('期间对照','Period comparison')}</small>`:''}${e.changed?`<div class="editline">${diffText(e.original,e.revised)}</div>`:''}
 ${(e.inherited?.length||p.excludeContext?.includes(focus))?`<small>${H((e.inherited||[]).join(' · '))}</small>${B('inherit',p.excludeContext?.includes(focus)?T('恢复上下文','Restore context'):T('本项不继承','Discard context'),'quiet')}`:''}
 <details><summary>${T('技术详情','Details')}</summary><code>${H(e.status)} · ${H(e.reason)}</code></details>`
}
function results(){
 const r=p.r;if(!r)return '';
 const list=visibleEntries(r),gaps=issueType||affectedOnly?[]:r.unparsed;
 const ids=list.map(([,i])=>i).concat(gaps.map((g,j)=>r.entries.length+j));
 if(ids.length&&!ids.includes(focus))focus=ids[0];
 const e=ids.length?current():null,j=focus-r.entries.length,gap=ids.length?gaps[j]:null;
 const active=e&&!e.changed&&e.suggestion&&p.mode!=='check';
 const total=pending(p);
 const label=active?adviceLabel(e):'';
 const diff=e&&(e.changed?e.revised:e.suggestion);
 const details=insightsView({calculations:(r.insights?.calculations||[]).filter(x=>!x.problem_id),conflicts:r.insights?.conflicts||[]});
 return `<section id="results">
 <div class="spread heading"><div><h1>${H(p.name)}</h1><div class="summaryline">${T('数值与关系 ','Claims ')}${r.verified} ${T('项已核验','verified')} / ${r.entries.length}　·　${T('待处理 ','Open ')}${total}${r.unparsed.length?T('（其中 ',' (incl. ')+r.unparsed.length+T(' 句缺依据）',' uncovered)'):''}${r.human?' · '+r.human+T(' 项人工确认',' manual'):''}</div></div>
 <div class="row">${!guide?B('focusEdit',T('编辑输入','Edit')):''}${B('deliveryPreview',T('交付预览','Preview'),'quiet')}${B('focusList',T('复核清单','Checklist'))}${exportView()}</div></div>
 ${p.impact?`<div class="row impact">${B('focusImpact',affectedOnly?T('返回全部','Show all'):T('仅看受影响项','Affected only'),'on')}${impactView()}</div>`:''}
 ${scopeWarning(r)}${details}
 <div class="triage">
 <article class="tasks"><div class="spread"><h2>${T('逐句复核','Review')} · ${ids.length+Number(!!r.scopeGap)}</h2>${B('filter',filter?T('全部','All'):T('仅待处理','Open only'),'quiet')}</div>
 <div class="tasklist">${scopeLink(p)}${list.map(([v,i])=>`<button class="choice ${focus===i?'on':''}" data-act="item:${i}">${state(v.status)}<small>${H(claimLabel(v)||v.revised)}</small></button>`).join('')}
 ${gaps.map((a,k)=>`<button class="choice ${j===k?'on':''}" data-act="item:${r.entries.length+k}">${state('NONE')}${p.proofs?.[k]?tag(T('人工说明','Note'),'manual'):''}<small>${H(a.text)}</small></button>`).join('')}</div>
 <details class="sort"><summary>${T('筛选和排序','Sort & filter')}</summary>
 <select aria-label="${T('问题类型','Issue type')}" id="issueType">${['','value','cite','review','conflict','done'].map((k,i)=>opt(k,[T('所有类型','All types'),T('数值','Value'),T('引用','Reference'),T('复核','Review'),T('冲突','Conflict'),T('已处理','Resolved')][i],issueType)).join('')}</select>${B('risk',sortRisk?T('按原文','Order'):T('按程度','Risk'))}</details></article>
 <article class="reading"><div class="spread"><strong>${H(p.report||T('报告正文','Report'))}</strong><small>${T('修订预览','Revision')}</small></div>
 <div class="report">${showReport(r)}</div><div id="review">${e?reviewPanel(e).replace('<details ><summary>','<details id="manualBox"><summary>').replace('<details open><summary>','<details open id="manualBox"><summary>'):gap?gapPanel(gap,j):r.scopeGap?scopeWarning(r):info(T('当前筛选无项目。','No items in this view.'))}</div></article>
 <button class="mobile-source" data-act="showSheet" aria-controls="facts" aria-expanded="false">${T("查看原表与证据","Source and evidence")} <span>+</span></button><aside id="facts">${e?facts(e):gap?`<h2>${T('此句尚缺依据','Missing evidence')}</h2><p>${gapReason(gap)}</p>${info(T('人工说明随复核清单导出，不改变核验结论。','Export notes in the checklist. Verification stays unchanged.'))}`:''}</aside>
 <div class="decision"><div class="delta">${diff?diffText(e.original,diff):H(gap?T('需人工核对，自动结论保持未覆盖','Review required, still uncovered'):e?.changed?T('已修订','Applied'):e?.revised||'')}</div>
 <div class="row">${B('undo',T('撤销','Undo'),'quiet')}${B('skip',T('跳过','Skip'))}${active?B('advance',label,'primary'):gap?B('focusGap',T('保存人工说明','Save note'),'primary'):e&&bad(e)&&p.mode!=='check'?B('focusNotes',T('补充证据','Add evidence'),'primary'):''}</div></div>
 </div>
 <div class="row extras">${active?B('accept',T('仅接受本项','Apply only')):''}${B('summary',T('复制摘要','Copy summary'))}${B('copy',T('复制修订稿','Copy draft'))}${p.mode!=='check'?B('batchEdit',T('批量修正预览','Preview edits')):''}${B('compare:'+p.id,T('版本记录','Versions'))}${B('update:'+p.id,T('更新原表','Update source'))}
 ${r.entries.some(v=>v.inherited?.length)||p.contextMode==='off'?B('inheritAll',T('应用上下文','Use context'))+B('inheritOff',T('不继承','No context')):''}
 <small>${T('J 下一项　K 上一项','J Next　K Previous')}</small></div>
 ${r.numbersOnly?info(T('仅核对数值，不保证引用完整。','Numbers only. Reference coverage was not required.'),'warn'):''}
 ${!guide?periodBar():''}
 <details><summary>${T('显示原稿','Original report')}</summary><pre>${H(p.text)}</pre></details></section>`
}
