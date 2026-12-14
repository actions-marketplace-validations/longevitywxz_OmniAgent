'use strict';
const catalog=()=>[
 [T('AI 研究报告','Model evaluation'),['Model','Version','Split','Accuracy','Unit'],[['Model A','v1','Test','91','%'],['Model A','v1','Dev','91','%']],'Model A v1 Test accuracy 91% [R2].'],
 [T('Excel 销售分析','Sales analysis'),en?['Region','Quarter','Sales','Unit']:['地区','季度','销售额','单位'],en?[['East','Q1','120','kUSD'],['South','Q1','80','kUSD'],['East','Q2','120','kUSD']]:[['华东','一季度','120','万元'],['华南','一季度','80','万元'],['华东','二季度','120','万元']],T('华东一季度销售额为120万元[R3]。华南一季度销售额为90万元[R2]。增长主要来自新客户。','East Q1 sales 120 kUSD [R3]. South Q1 sales 90 kUSD [R2]. Growth came mainly from new customers.')],
 [T('Agent 最终交付','Agent delivery'),['Service','Build','Latency','Unit'],[['API','v1','72','ms'],['API','v2','72','ms']],'API v1 latency 72 ms [R2].'],
 [T('科研论文','Research paper'),['Sample','Light','Rate','Unit'],[['Cat-A','Xe','28','umol/g/h'],['Cat-A','LED','30','umol/g/h']],'Cat-A Xe rate 28 umol/g/h [R2].'],
 [T('GitHub README 指标','GitHub README'),['Library','Build','P95','Unit'],[['Atlas','v1','73','ms'],['Atlas','v2','73','ms']],'Atlas v1 P95 73 ms [R2].'],
 [T('软件性能','Software performance'),['Service','Stage','Latency','Unit'],[['Cart','Prod','11','ms'],['Cart','QA','10','ms']],'Cart Prod latency 11 ms [R2].'],
 [T('财务报表','Financial statement'),['Branch','Period','Revenue','Currency'],[['East','FY25','800','USD'],['West','FY25','920','USD']],'East FY25 revenue 800 USD [R2].'],
 [T('AI 周报','Weekly report'),['Team','Week','Score','Unit'],[['Red','W1','92','pt'],['Red','W2','96','pt']],'Red W1 score 92 pt [R2].'],
 ...templates.map(t=>[t.name,t.columns,t.rows,t.report])
];
async function loadExample(i,tourOnly=false){
 reset();const [name,columns,rows,text]=catalog()[i],csv=[columns,...rows].map(r=>r.join(',')).join('\n');
 await upload([new File([csv],'sample-'+(i+1)+'.csv')]);p.name=name;p.text=text;src().rule=keysAuto(src());render();if(!tourOnly)await verify()
}
function saved(){return JSON.parse(localStorage.oaRules10||'[]')}
function templateView(){
 return `<h1>${T('模板与案例','Templates and examples')}</h1><p>${T('构造案例可直接复核。字段映射仅对列名和顺序一致的表复用。','Try a synthetic report. Saved rules require identical column names and order.')}</p>
 <div class="row">${B('shareRules',T('导出团队规则','Export team rules'))}${B('import',T('导入规则或批注','Import rules or notes'))}${link('/studio',T('全部单条案例','Single record lab'))}</div>
 <section class="three">${saved().map((x,i)=>`<article><h2>${H(x.name)}</h2><p>${H(x.columns.join(' · '))}</p>${B('rule:'+i,T('用于当前项目','Apply to project'))} ${B('forget:'+i,T('移除','Remove'))}</article>`).join('')}
 ${catalog().map(([name,cols,rows,s],i)=>`<article><div class="kicker">Example / ${String(i+1).padStart(2,'0')}</div><h2>${H(name)}</h2><p>${H(s)}</p>${B('try:'+i,T('运行案例 →','Run example →'))}</article>`).join('')}</section>`
}
function historyView(){
 const v=p.versions;
 return `<div class="spread"><h1>${T('项目、文件与审阅','Projects, files & review')}</h1>${link('/workspace#dashboard',T('打开经典项目库','Classic project library'))}</div>
 <section class="grid"><article><h2>${T('最近项目','Recent projects')}</h2>
 ${seriesLinks(p.r?p:all.find(v=>v.r))}
 ${projects(all)}
 ${all.some(x=>x.impact)?`<h3>${T('本期变化','Changes this period')}</h3>${all.filter(x=>x.impact).map(x=>B('deliveryChanges:'+x.id,x.name+' · '+x.impact.rows.length)).join('')}`:''}
 <details><summary>${T('证据库与我的文件','My files & evidence')}</summary>${all.map(x=>`<h3>${H(x.name)}</h3>${x.files.map(f=>`<p>${H(display(f))} · ${f.rows.length}<br><small>SHA256 ${H(f.sha)}</small></p>`).join('')}`).join('')}</details></article>
 <article><h2>${H(p.name||T('打开项目后查看版本','Open a project to see revisions'))}</h2>
 ${v.length?`<div class="row">${B('go:check',T('继续处理','Resume'))}${B('notes',T('导出批注','Export notes'))}${B('import',T('合并批注','Merge notes'))}${B('removeProject',T('删除本地项目','Delete local project'))}</div>
 <p class="space">${T('批注以原始证据与原文摘要绑定。导出包含批注和被评句，请仅交给授权协作者。','Notes bind to the source and original report. Share comments and quoted sentences only with authorized reviewers.')}</p>
 <h3>${T('核验版本对比','Compare checks')} · ${v.length}</h3>
 <div class="row">${[0,1].map(j=>`<select id="ver${j}" aria-label="Revision ${j+1}">${v.map((x,i)=>opt(i,'v'+(v.length-i)+' · '+stamp(x.time),j)).join('')}</select>`).join('')}${B('versions',T('对比','Compare'))}</div><div id="versionDiff"></div>
 ${v.map((x,i)=>`<details><summary>v${v.length-i} · ${H(x.summary)}</summary><pre>${H(x.text)}</pre><small>${H(x.codes.join(' · '))}</small></details>`).join('')}`:''}</article></section>`
}
const ops={yoy:['同比增长','Year over year'],mom:['环比增长','Period over period'],percent:['百分比','Percentage'],sum:['求和','Sum'],mean:['平均值','Mean'],diff:['差值','Difference'],max:['最大值','Maximum'],min:['最小值','Minimum'],rank:['排名','Rank'],group:['分组聚合','Group by'],convert:['单位换算','Convert']};
function toolsView(){
 return `<h1>${T('计算过程核验','Check a calculation')}</h1><p>${T('按明确的数据和顺序核对报告中的推导数值。仅复算所选范围。','Verify the selected calculation and its input order, independently of prose.')}</p>
 <section class="grid"><article><label>${T('计算类型','Operation')}<select id="op">${Object.entries(ops).map(([k,v])=>opt(k,v[+en])).join('')}</select></label>
 <label>${T('数值（用逗号分隔，增长率先旧后新，百分比先分子后分母）','Values in order, old then new or numerator then denominator')}<input id="values" value="100,120"></label>
 <label>${T('输入单位','Input unit')}<input id="cu" value="${T('万元','USD')}"></label>
 <label>${T('报告结果（可空，百分数只填数字，排名或分组填 JSON）','Claim (optional, numbers without %, JSON for ranks/groups)')}<input id="claim" value="25"></label>
 <label>${T('转换目标单位','Convert to')}<input id="to" placeholder="kg"></label>
 <label>${T('分组名称与聚合方式','Groups and aggregate')}<input id="groups" placeholder="A,A,B"><select id="agg">${['sum','mean','max','min','count'].map(k=>opt(k,k)).join('')}</select></label>
 ${src()?.rows?.length?`<label>${T('从当前原表取值（逗号分隔引用）','Use current evidence (comma-separated refs)')}<input id="refs" placeholder="R1,R2"></label><small>${H(display(src()))} · ${H(src().columns[src().rule.value])}</small>`:''}
 <div class="row space">${B('calculate',T('重新计算','Recalculate'),'primary')}${B('go:check',T('返回报告','Back to report'))}</div></article><article><h2>${T('复算过程与依据','Calculation & inputs')}</h2><div id="math">${info(T('示例：从 100 到 120，报告声称同比增长了 25%。','Example claim of 25% growth from 100 to 120.'))}</div></article></section>`
}
async function calculate(){
 const op=$('op').value,c=$('claim').value.trim(),split=s=>s.split(/[,，]/).map(x=>x.trim());
 const q={op,values:split($('values').value),unit:$('cu').value.trim()};
 if(c)q.claim=['rank','group'].includes(op)?JSON.parse(c):c;
 if(op==='group'){q.groups=split($('groups').value);q.aggregate=$('agg').value}
 if(op==='convert')q.to_unit=$('to').value.trim();
 if($('refs')?.value.trim()){
  const f=src();q.refs=split($('refs').value);const rs=q.refs.map(s=>/^R[1-9]\d*$/.test(s)&&f.rows[Number(s.slice(1))-1]);
  if(rs.some(x=>!x)||new Set(q.refs).size!==rs.length)throw Error('Invalid or duplicate references / 引用无效或重复');
  q.values=rs.map(row=>row[f.rule.value]);q.unit=f.rule.unit==null?'':rs[0][f.rule.unit];
  if(f.rule.unit!=null)q.units=rs.map(row=>row[f.rule.unit]);$('values').value=q.values.join(',');$('cu').value=q.unit
 }
 $('math').innerHTML='';
 const r=await api({action:'calculate',request:q});
 $('math').innerHTML=`${tag(r.status,r.status==='MATCH'?'good':r.status==='MISMATCH'?'bad':'gray')}<h1 class="space">${H(typeof r.result==='string'?r.result:raw(r.result))} ${H(r.unit)}</h1><pre>${H(r.formula)}</pre>${info((en?r.reason_en:r.reason)||r.status)}<pre>${H(raw(q,null,2))}</pre>`
}
function helpView(){return `<h1>${T('帮助与设置','Help & settings')}</h1><section class="grid"><article><h2>${T('第一次核验','First check')}</h2>${B('tour',T('用示例试一次','Replay guide'),'primary')}
 <p>${T('拖入 CSV 或 Excel，选择工作表。R1 是不含表头的第一条数据，无需事先添加引用列。缺引用时只能定位支持记录。','Drop CSV or Excel and select a sheet. R1 is the first data row after the header. Without references, lookup only finds supporting records.')}</p>
 <p>${T('蓝色条件用于区分记录，紫色指标可多选。相同列名的辅助表会按完整条件比对。PDF 和 Word 可作为人工补充材料，报告可直接拖入文本框。','Choose one or more metrics. Other sheets with matching fields are compared by all keys. PDF and Word provide context. Drop a report into the text field.')}</p>
 <p>${T('J/K 切换异常。核验只覆盖提取的数值句。人工补证独立计数，修订稿仍需复读。','J/K navigates exceptions. Review covers extracted points only. Manual evidence is counted separately. Read the revision before use.')}</p>
 <div class="row">${['MATCH','SEMANTIC_REVIEW','VALUE_MISMATCH','NONE','MANUAL','SOURCE_CONFLICT'].map(state).join('')}</div></article>
 <article><h2>${T('本机工作空间','Local workspace')}</h2>
 <p>${T('文件发送到本机服务处理。已核验项目（含原文、导入表与批注）保存在当前浏览器，项目与证据页可删除。团队通过 JSON 文件交换规则与批注，不自动同步。','Files go to your local Studio process. Checked reports, tables and notes persist in this browser. Delete projects in History. Share rules and notes via JSON without automatic sync.')}</p>
 <div class="row">${B('lang',en?'中文':'English')}${link('/console',T('开发者模式','Developer mode'))}${link('/workspace#dashboard',T('经典工作台','Classic workspace'))}${link('https://github.com/longevitywxz/OmniAgent/blob/main/docs/schedule.md',T('批量与定期核验','Batch & scheduled runs'))}</div></article></section>`}

async function identity(){
 const s=raw([src().columns,src().rows,src().rule,p.text]);
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,'0')).join('')
}
function valid(x){
 if(!Array.isArray(x?.columns)||!x.columns.every(s=>typeof s==='string')||typeof x.name!=='string'||!Array.isArray(x.rule?.keys))return false;
 const r=x.rule,vs=metrics(r);
 if(Object.keys(r).some(k=>!['keys','value','values','unit'].includes(k))||('values' in r&&!Array.isArray(r.values))||new Set(x.columns).size!==x.columns.length||x.columns.some(s=>!s.trim()))return false;
 if(!Array.isArray(vs)||!vs.includes(r.value))return false;const a=[...r.keys,...vs,...(r.unit===null?[]:[r.unit])];
 return r.keys.length>0&&new Set(a).size===a.length&&a.every(i=>Number.isInteger(i)&&i>=0&&i<x.columns.length)
}
const rulesSave=xs=>localStorage.oaRules10=raw(xs.slice(0,100));
async function importShare(x){
 const f=x.files[0];x.value='';if(!f)return;if(f.size>1048576)throw Error('1 MiB max');
 const d=JSON.parse(await f.text());
 if(d.schema==='oa-rules-1'&&Array.isArray(d.rules)&&d.rules.every(valid))rulesSave([...d.rules,...saved()]);
 else if(d.schema==='oa-notes-1'&&p.r&&d.digest===await identity()&&Array.isArray(d.notes)&&d.notes.every(c=>['original','time','who','note'].every(k=>typeof c[k]==='string'))){
  const used=new Set(p.comments.map(x=>raw(x)));for(const c of d.notes)if(!used.has(raw(c))){p.comments.push(c);used.add(raw(c))}await persist()
 }else throw Error(T('格式错误或批注不属于当前原文和原表','Invalid format or notes for another document'));
 render();toast(T('已导入，导入内容不改变判定。','Imported without changing any decision.'))
}
async function more(a,b){
 const i=Number(b),f=src(),xs=saved();
 if(a==='import')return $('share').click();
 if(a==='shareRules')return saveJSON({schema:'oa-rules-1',rules:xs},'OmniAgent-rules.json');
 if(a==='saveRule'){
  const x={name:p.name||display(f),columns:f.columns,rule:f.rule};
  if(!valid(x))throw Error(T('请选条件列与数值列','Select keys and a value'));
  rulesSave([x,...xs]);toast(T('模板已保存到本机','Template saved'));return
 }
 if(a==='rule'||a==='useRule'){
  const x=a==='rule'?xs[i]:xs.find(x=>raw(x.columns)===raw(f?.columns));
  if(!x||raw(x.columns)!==raw(f?.columns)||!valid(x))throw Error(T('没有列名与顺序相同的原表和规则','A matching sheet and rule are required'));
  f.rule=copy(x.rule);invalidate();go('check');return
 }
 if(a==='forget'){xs.splice(i,1);rulesSave(xs);render();return}
 if(a==='versions'){
  const [x,y]=[0,1].map(n=>p.versions[Number($('ver'+n).value)]);
  const left=x.text.split('\n'),right=y.text.split('\n');
  $('versionDiff').innerHTML=versionTable(changeRows(y,x))+`<p>${H(x.codes.join(' · '))} → ${H(y.codes.join(' · '))}</p><div class="report">${Array.from({length:Math.max(left.length,right.length)},(_,i)=>left[i]===right[i]?H(left[i]):`<del>${H(left[i])}</del><br><ins>${H(right[i])}</ins>`).join('<br>')}</div>`;return
 }
 if(a==='notes')return saveJSON({schema:'oa-notes-1',digest:await identity(),notes:p.comments},'OmniAgent-notes.json');
 if(a==='removeProject'&&confirm(T('删除本项目及其本地历史？','Delete this project and local history?'))){await dbop('delete',p.id);all=all.filter(x=>x.id!==p.id);reset();render()}
 if(a==='calculate')return calculate()
}
