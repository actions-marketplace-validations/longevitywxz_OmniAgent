'use strict';
const metrics=r=>r.values||[r.value];
const moneyCols=/销售额|利润|成本|订单量|订单数|准确率|召回率|转化率|增长率|毛利|金额|数量|占比|收入|营收|销量|数值|吞吐量|延迟|速率|价格|均价|支出|评分|产量|精确率|净利|费用|浓度|^(?:p\d+|accuracy|precision|recall|amount|sales|profit|cost|orders|throughput|latency|revenue|value|score|rate|quantity|income|conversion|growth|price|f1)(?:\s|$)/i;
function keysAuto(f){
 const col=f.columns,u=col.findIndex(x=>/^(单位|币种|unit|units|currency)$/i.test(x.trim()));
 const ids=col.map((_,i)=>i).filter(i=>i!==u);
 let values=ids.filter(i=>moneyCols.test(col[i].trim())&&!/编号|代码|时间|日期|类别|版本|(?:^| )id$|region|date|version/i.test(col[i]));
 if(!values.length||values.length===ids.length)values=[ids.at(-1)];
 return {value:values[0],...(values.length>1?{values}:{}),unit:u<0?null:u,keys:ids.filter(i=>!values.includes(i))}
}
function mapping(f,tableOnly=false){
 const r=f.rule,vs=metrics(r),ignored=f.columns.length-r.keys.length-vs.length-Number(r.unit!=null);
 const u=r.unit==null?T('未选择','Not selected'):[...new Set(f.rows.map(row=>row[r.unit]).filter(Boolean))].slice(0,5).join(' / ');
 const choice=i=>vs.includes(i)?'value':i===r.unit?'unit':r.keys.includes(i)?'key':'skip';
 const grid=`<div class="scroll"><table><thead><tr>${f.columns.map((x,i)=>`<th>${H(x)}${tableOnly?'':`<select aria-label="${H(x)}" class="kind-${choice(i)}" data-role="${i}">${['key','value','unit','skip'].map((v,j)=>opt(v,[T('条件','Key'),T('指标','Metric'),T('单位','Unit'),T('忽略','Ignore')][j],choice(i))).join('')}</select>`}</th>`).join('')}</tr></thead><tbody>${f.rows.slice(0,4).map(row=>'<tr>'+row.map(x=>'<td>'+H(x)+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
 if(tableOnly)return grid;
 return `<div class="map space">
 <strong>${T('已识别','Detected')} ${r.keys.length} ${T('个条件','keys')} · ${vs.length} ${T('个指标','metrics')} · ${f.rows.length} ${T('条记录','records')}</strong>
 <div class="row">${tag(T('条件 ','Keys ')+r.keys.map(i=>f.columns[i]).join(' / '),'manual')}${tag(T('指标 ','Metrics ')+vs.map(i=>f.columns[i]).join(' / '),'conflict')}${tag(T('单位 ','Unit ')+u,r.unit==null?'warn':'good')}</div>
 ${ignored?info(T('有列已忽略，请检查是否会合并不同记录。','Ignored fields can merge distinct records.'),'warn'):''}
 ${Object.keys(f.formulas||{}).length?`<details><summary>${T('公式或错误格未作为数值核验','Formulas and errors excluded')} · ${Object.keys(f.formulas).length}</summary>${Object.entries(f.formulas).map(([k,v])=>`<p>${H(k)} · ${H(v)}</p>`).join('')}</details>`:''}
 ${(f.warnings||[]).map(x=>info(x,'warn')).join('')}
 <details id="fieldEdit" ${!r.keys.length||vs[0]<0||openMap?'open':''}><summary>${T('调整字段与预览原表','Edit columns & preview')}</summary>${grid}
 <small>${T('保留区分记录的全部条件，可选多个指标。R1 是第一条数据。','Keep all identifying fields. Select multiple metrics. R1 is the first data row.')}</small>
 <div class="row space">${B('saveRule',T('保存字段模板','Save mapping'))}${B('useRule',T('套用已存模板','Reuse mapping'))}</div></details>
 ${B('confirmFields',T('确认并继续','Confirm columns'),'on')}</div>`
}
let openMap=false;
function cellLabel(f,row,col){
 if(row==null||col==null||col<0)return '';
 let n=col+1,letter='';while(n){letter=String.fromCharCode(65+(n-1)%26)+letter;n=Math.floor((n-1)/26)}
 return letter+(f.lines?.[row]??row+2)
}
function diffText(a,b){
 const tokens=s=>s.match(/\[R\d+\]|[+-]?\d+(?:\.\d+)?|[\s\S]/gu)||[];
 const x=tokens(a),y=tokens(b);let i=0,j=0;
 while(i<x.length&&i<y.length&&x[i]===y[i])i++;
 while(j<x.length-i&&j<y.length-i&&x[x.length-1-j]===y[y.length-1-j])j++;
 const prev=x.slice(i,x.length-j).join(''),after=y.slice(i,y.length-j).join('');
 return H(x.slice(0,i).join(''))+(prev?'<del>'+H(prev)+'</del> ':'')+(after?'<ins>'+H(after)+'</ins>':'')+H(x.slice(x.length-j).join(''))
}
function claimLabel(e){
 const keys=src().rule.keys.map(k=>e.fields.find(f=>f.index===k)?.claim).filter(Boolean);
 return [...keys,e.status==='CLAIM_METRIC_MISSING'?T('指标待确认','Unknown metric'):e.metric].filter(Boolean).join(' · ')
}
function summaryText(r){
 const n=k=>r.entries.filter(x=>categories(x)===k).length;
 const parts=[T('共 '+r.entries.length+' 项数值声明',r.entries.length+' statements'),r.verified+T(' 项已核验',' verified')];
 for(const [count,zh,english] of [
  [r.entries.filter(e=>e.changed).length,' 项已修订',' edited'],[r.human,' 项人工补证',' manual'],
  [n('value'),' 处数值或单位问题',' value or unit issues'],[n('cite'),' 处引用问题',' citation issues'],
  [n('review')+n('conflict'),' 处待复核',' requiring review'],[r.unparsed.length,' 处未覆盖',' uncovered'],
  [rowProblems(r),' 处计算或内部一致性提示',' derived or internal issues']
 ])if(count)parts.push(count+T(zh,english));
 return parts.join(T('，',' · '))+T('。','.')+(r.numbersOnly?T(' 仅查数值，未要求补齐引用。',' Reference completeness was not required.'):'')
}
function insightsView(x,internal=false){
 if(!x)return '';
 return (x.calculations||[]).map(c=>`<div class="notice ${c.status==='MATCH'?'good':c.status==='MISMATCH'?'bad':'warn'}"><strong>${T('计算复核','Calculation')} · ${H(c.metric)}${c.status==='MATCH'?T(' · 一致',' · Matched'):c.status==='MISMATCH'?T(' · 不一致',' · Mismatch'):T(' · 待确认',' · Review')}</strong>　${H(c.text)}<br>${H(c.formula)} ${H(c.formula?'':c.result)} ${H(c.formula?'':c.unit)}　${H(en?'':c.reason)}　${H((c.refs||[]).join(' / '))}
 ${c.point?`<p>${T('原始数值','Point value')} · ${H(c.point.claim)} → ${H(c.point.result)} · ${H(c.point.status)}</p>`:''}<details><summary>${T('查看复算依据','Calculation details')}</summary><pre>${H(raw(c.evidence,null,2))}</pre></details></div>`).join('')+
 (x.conflicts||[]).map(c=>`<div class="notice warn"><strong>${T('文档内部不一致','Internal inconsistency')} · ${H(c.metric)}</strong><p>${H(c.reason)}</p>${c.items.map(z=>'L'+H(z.line)+'　'+H(z.text)).join('<br>')}</div>`).join('')+
 (internal&&!x.conflicts?.length?info(T('当前识别范围内未发现冲突，未对照外部证据。','No detected conflicts. No external evidence was checked.')):'')
}
function explain(e){
 if(e.relation)return en?(e.status==='MATCH'?'Calculation matches the original records.':'Check the calculation, comparison direction and the original records.'):e.relation.reason;
 const keys=e.fields.filter(f=>src().rule.keys.includes(f.index)),vals=keys.map(f=>f.claim).join(' · '),source=keys.map(f=>f.raw).join(' · '),metric=e.metric||src().columns[e.value_col??src().rule.value];
 const wrong=keys.filter(x=>x.state==='DIFF').map(x=>x.column).join('、');
 const value=e.fields.find(f=>f.index===(e.value_col??src().rule.value));
 switch(e.status){
 case 'CITATION_KEY_MISMATCH':return T(`引用的${wrong||'条件'}不符。报告写的是“${vals}”，${e.ref} 指向“${source}”。`,`The report says “${vals}”, but ${e.ref} refers to “${source}”.`)+(e.suggested_ref?T(' 建议改为 ',' Use ')+e.suggested_ref:T(' 请核对条件和行号。',' Check keys and row.'))
 case 'VALUE_MISMATCH':return T(`${vals}的${metric}写成了 ${e.actual}，原始记录是 ${e.expected??value?.raw??'—'}。请对照原表修改。`,`${metric}: ${e.actual} in the report, ${e.expected??value?.raw??'—'} in the source. Check the source row.`)
 case 'SUPPORTED':return T('数值与原表一致，尚未添加引用。请核对建议行。','The value matches. Check the suggested citation.')
 case 'MATCH':return e.numbers_only&&!e.reference_checked?T('数值与原表一致，尚未添加引用。','Value matches without a citation.'):T('所选字段与引用均匹配。','Selected fields and citation match.')
 case 'CLAIM_METRIC_MISSING':return T('请在本句补写具体指标名称，或核对前文后恢复上下文。','Name the metric in this sentence or review and restore context.')
 case 'CLAIM_KEY_MISSING':return T('请在原句补充以下条件，或检查列的用途。','Specify the missing fields or check the mapping. ')+keys.filter(f=>!f.claim).map(f=>f.column).join(' · ')
 case 'SOURCE_CONFLICT':case 'GROUP_CONFLICT':return T('来源记录不一致，请先核对原始数据和口径。','Sources disagree. Resolve the records first.')
 case 'SEMANTIC_REVIEW':return T('仍有单位、比较关系或限定语需要确认。请补充证据，或拆成更明确的句子。','Check units and qualifiers. Provide evidence or split the statement.')
 case 'UNIT_MISMATCH':case 'CLAIM_UNIT_MISSING':return T('请核对单位及量级，不要只改数字。','Check units and scale before changing a value.')
 default:return T(e.reason+' 请核对原文与对应单元格。','Check the source and the original wording.')
 }
}
const batchable=e=>e.eligible&&!e.changed&&e.suggestion&&['VALUE_MISMATCH','CITATION_KEY_MISMATCH','SUPPORTED'].includes(e.status)&&!e.conflict;
function batchDialog(){
 const selected=p.r.entries.map((e,i)=>[e,i]).filter(([e])=>batchable(e));
 if(!selected.length)return toast(T('暂无依据明确的修订项。','No unambiguous edits.'))
 $('modal').innerHTML=`<h2>${T('预览批量修订','Review batch')} · ${selected.length}</h2>${selected.map(([e,i])=>`<label class="line"><input type="checkbox" checked data-batch="${i}"> ${diffText(e.original,e.suggestion)}</label>`).join('')}<div class="row space">${B('cancel',T('取消','Cancel'))}${B('applyBatch',T('确认并重新核验','Confirm & recheck'),'primary')}</div>`;
 $('modal').showModal()
}
async function applyBatch(){
 const before=copy(p.edits),ids=[...document.querySelectorAll('[data-batch]:checked')].map(x=>+x.dataset.batch);
 $('modal').close();if(!ids.length)return;
 for(const i of ids){const e=p.r.entries[i];if(batchable(e))p.edits[i]={...p.edits[i],original:e.original,time:now(),accept:true}}
 try{await verify();undo.push(before);render()}catch(err){p.edits=before;throw err}
}
function exportView(){
 return `<div class="row"><select id="format" aria-label="${T('导出格式','Export format')}">${[['zip',T('完整报告包 ZIP','Complete ZIP')],['docx',T('修订 Word','Revised Word')],['tracked',T('带修改痕迹 Word','Tracked Word')],['xlsx',T('证据明细 Excel','Evidence Excel')],['pdf',T('核验摘要 PDF','Summary PDF')],['json','JSON']].map(v=>opt(...v)).join('')}</select>${B('bundle',T('下载报告 ↓','Download ↓'),'primary')}</div>`
}
function steps(){
 const active=p.r?2:files().length?1:0;
 return `<div class="steps">${[T('导入文件','Import'),T('确认数据','Confirm'),T('检查问题','Review'),T('导出报告','Export')].map((v,i)=>`<button data-act="step:${i}" class="${i===active?'on':''}" ${i>active&&active<2?'disabled':''}>${i<active?'✓':i+1}　${v}</button>`).join('')}</div>`
}
function visibleEntries(r){
 const list=r.entries.map((x,i)=>[x,i]).filter(([e,i])=>(!filter||bad(e))&&(!affectedOnly||p.impact?.rows.some(z=>z.i===i))&&(!issueType||categories(e)===issueType));
 if(sortRisk)list.sort(([a],[b])=>['conflict','value','cite','review','done'].indexOf(categories(a))-['conflict','value','cite','review','done'].indexOf(categories(b)));
 return list
}
