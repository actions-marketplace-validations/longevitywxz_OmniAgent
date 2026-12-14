/* Local, in-memory two-table workflow. All candidate cells render as plain text. */
(()=>{
const host=document.getElementById('local'),data={},names={},texts={},generation={source:0,claims:0};
const el=k=>document.getElementById('csv-'+k),tr=(en,cn)=>document.documentElement.lang.startsWith('zh')?cn:en;
const kinds=['source','claims'];
const aliases=[
 ['sales','salesamount','revenue','营收','销售额','销售收入','营业收入','收入'],
 ['region','area','地区','区域'],['quarter','季度'],['year','年份','年度'],
 ['unit','units','单位'],['currency','币种'],['value','数值'],['amount','金额'],
 ['version','版本'],['model','模型'],['accuracy','准确率'],['latency','延迟']
];
const norm=s=>s.trim().toLowerCase().replace(/[\s_-]/g,'');
const family=s=>aliases.find(a=>a.includes(norm(s)))||[norm(s)];
const matches=(cols,fn)=>cols.flatMap((c,i)=>fn(norm(c))?[i]:[]);
const metric=s=>[0,6,7,10,11].some(i=>aliases[i].includes(s))||/^(p95|score|price|profit|rate|得分|价格|利润|比率)$/.test(s);
const unique=items=>items.length===1?items[0]:'';
const node=(tag,text,cls='')=>{const n=document.createElement(tag);n.textContent=text;n.className=cls;return n};
let seq=0,state=null,options=null,pending={};

function clear(){
 seq++;state=null;options=null;el('download').hidden=true;el('result').replaceChildren()
}
function error(e){
 const cn={INVALID_CSV:'请检查 CSV 引号和编码，文件不能超过 1 MiB。',TABLE_LIMIT:'最多 32 列、2000 行数据。',EMPTY_TABLE:'请提供表头及至少一行数据。',INVALID_HEADER:'表头不能为空，每个名称最多 128 个字符。',DUPLICATE_HEADER:'表头有重复，请先改成不同的列名。',ROW_WIDTH:'各行列数需和表头一致，请检查空行和分隔符。',INVALID_MAPPING:'至少选一个匹配条件。条件、数值、单位及引用不能复用同一列。',CRYPTO_REQUIRED:'请用支持 Web Crypto 的浏览器在 HTTPS、本地文件或 localhost 中打开。'};
 return e.code?tr(e.message,cn[e.code]||'请检查文件格式和字段选择。'):e.message
}
function download(filename,body,type){
 const a=document.createElement('a');a.download=filename;a.href=URL.createObjectURL(new Blob([body],{type}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
function select(id,cols,chosen,placeholder){
 const s=el(id);s.replaceChildren(new Option(placeholder||tr('Choose a column','请选择列'),''));
 cols.forEach((n,i)=>s.add(new Option(n,String(i))));s.value=String(chosen)
}
function roles(){
 const v=el('value').value,u=el('unit').value;
 data.source.columns.forEach((_,i)=>{
  const k=el('key'+i),role=el('role'+i),type=String(i)===v?tr('Value','数值'):String(i)===u?tr('Unit','单位'):'';
  if(type)k.checked=false;
  k.disabled=!!type;
  role.textContent=type|| (k.checked?tr('Matching condition','匹配条件'):tr('Ignored','不参与核验'))
 });
 const missing=data.source.columns.filter((_,i)=>(el('key'+i).checked||el('key'+i).disabled)&&el('map'+i).value==='');
 el('hint').textContent=!v?tr('Choose the source value column.','请选择原表的数值列。'):missing.length?tr('Choose the corresponding claim column for ','需要手选对应列 · ')+missing.join(' / '):''
}
function mapping(saved){
 const {source:s,claims:c}=data;if(!s||!c)return;
 const v=unique(matches(s.columns,metric));
 const unit=matches(s.columns,x=>aliases[4].includes(x)||aliases[5].includes(x));
 const ref=matches(c.columns,x=>/^(ref|reference|citation|引用|引用行|来源行|行号)$/.test(x));
 const optional=(id,list,cols)=>{
  select(id,cols,unique(list),tr('None','无'));
  if(list.length>1){el(id).add(new Option(tr('Multiple options · choose','多列候选，请选择'),'?'));el(id).value='?'}
 };
 select('value',s.columns,v);optional('unit',unit,s.columns);optional('ref',ref,c.columns);
 el('fields').replaceChildren();
 s.columns.forEach((name,i)=>{
  const line=document.createElement('label'),k=document.createElement('input'),m=document.createElement('select');
  k.type='checkbox';k.id='csv-key'+i;k.checked=i!==v&&!unit.includes(i);
  k.setAttribute('aria-label',tr('Use as condition ','作为条件 ')+name);
  const role=node('small','');role.id='csv-role'+i;
  m.id='csv-map'+i;m.setAttribute('aria-label',tr('Map ','对应列 ')+name);
  line.append(k,node('span',name),role,m);el('fields').append(line);
  const candidates=matches(c.columns,n=>family(name).includes(n));
  select('map'+i,c.columns,unique(candidates),candidates.length>1?tr('Multiple options · choose','多列候选，请选择'):tr('Choose a column','请选择列'))
 });
 el('panel').hidden=false;
 if(saved)for(const [id,val] of Object.entries(saved)){const n=document.getElementById(id);if(n)n[n.type==='checkbox'?'checked':'value']=val}
 roles()
}
function invalidate(key){
 generation[key]++;clear();delete data[key];delete names[key];delete pending[key];
 el(key+'name').textContent='';el('panel').hidden=true
}
async function load(key,file){
 invalidate(key);
 const ticket=generation[key];
 try{
  if(file&&file.size>1048576)throw Error(tr('Up to 1 MiB per file.','单个文件最多 1 MiB。'));
  let content=file?new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()):texts[key]||'';
  if(ticket!==generation[key])return;
  const sep=(file?/\.tsv$/i.test(file.name):content.split(/\r?\n/,1)[0].includes('\t'))?'\t':',';
  data[key]=OmniAgent.parseCSV(content,sep);
  if(file){texts[key]='';el(key+'text').value=''}else el(key).value='';
  names[key]=file?file.name:'';
  filename(key);mapping()
 }catch(e){
  if(ticket===generation[key]){
   pending[key]=e instanceof TypeError?Error(tr('Use UTF-8 text.','请使用 UTF-8 编码。')):e;
   el(key+'name').textContent=error(pending[key]);el(key+'name').className='exception'
  }
 }
}
function filename(k){
 if(data[k]){el(k+'name').className='';el(k+'name').textContent=(names[k]||tr('Pasted','粘贴内容'))+' · '+data[k].rows.length+tr(' rows',' 行')}
}
function explanation(row){
 const {keys,value,unit}=options,A=data.source.rows[row.source],B=data.claims.rows[row.index];
 const show=(pair)=>A[pair[0]].slice(0,100),submitted=(pair)=>B[pair[1]].slice(0,100);
 if(row.code==='CITATION_KEY_MISMATCH'){
  const p=keys.find(pair=>A[pair[0]]!==B[pair[1]]);
  if(p)return data.source.columns[p[0]]+tr(' should be ','应为 ')+submitted(p)+tr(', but the cited row says ','，引用行是 ')+show(p)
 }
 if(row.code==='VALUE_MISMATCH'||row.code==='UNIT_MISMATCH'){
  const p=row.code==='VALUE_MISMATCH'?value:unit;
  return data.source.columns[p[0]]+tr(' submitted as ','提交为 ')+submitted(p)+tr(', source shows ','，原表为 ')+show(p)
 }
 const cn={CLAIM_KEY_MISSING:'缺少必要条件，请补齐后重试。',DUPLICATE_ITEM:'相同条件重复提交，请只保留一条。',CITATION_INVALID:'引用需填写有效数据行号，例如 1 或 R1。',KEY_NOT_FOUND:'原表中没有这组条件。',GROUP_MEASUREMENT_MISSING:'同条件的原始记录缺少数值或单位。',SOURCE_VALUE_UNSUPPORTED:'原表数值格式或精度不受支持。',GROUP_CONFLICT:'同条件下的数值或单位相互冲突。',CLAIM_VALUE_MISSING:'待核验表缺少数值。',CLAIM_UNIT_MISSING:'待核验表缺少单位。',MATCH:'所选字段与原表一致。'};
 return row.code==='MATCH'?tr('Selected fields match the source.',cn.MATCH):tr(row.reason,cn[row.code]||'请复查这行数据。')
}
function results(){
 const x=state,{keys}=options,output=el('result');
 output.replaceChildren();
 const full=options.requireCompleteCoverage;
 const seen=new Set(data.claims.rows.map(row=>JSON.stringify(keys.map(p=>row[p[1]]))));
 const groups=new Map(),unresolved=new Set(x.coverage.unresolved_source_rows);
 data.source.rows.forEach((row,i)=>{if(!unresolved.has(i)){const fields=keys.map(p=>row[p[0]]);groups.set(JSON.stringify(fields),fields)}});
 const missed=[...groups].filter(([k])=>!seen.has(k)).map(([,v])=>v);
 const box=node('div','','summary32');
 box.append(node('strong',tr('Submitted rows correct ','已提交正确 ')+x.summary.passed+'/'+x.summary.total+' · '+tr('Source groups covered ','原表覆盖 ')+(groups.size-missed.length)+'/'+groups.size));
 box.append(node('p',(x.allowed?tr('Passed','通过'):tr('Review required','需复核'))+' · '+(full?tr('Every source group is required.','要求覆盖全部原表组合。'):tr('Only submitted rows are checked.','只核对已提交内容。')),x.allowed?'':'exception'));
 if(missed.length){
   box.append(node('p',full?tr('Missing combinations','缺失组合'):tr('Outside the submission, for reference','本次未提交的组合，仅供参考'),full?'exception':''));
   const list=document.createElement('ul');
   for(const a of missed)list.append(node('li',a.join(' · ')));
   box.append(list)
 }
 if(unresolved.size)box.append(node('p',tr('No usable source key, excluded from group count ','原表条件缺失，不计入组合数 ')+[...unresolved].map(i=>'R'+(i+1)).join(', ')));
 box.append(node('small',x.code));output.append(box);
 for(const r of x.rows){
  const record=node('div','','record32');
  const label=node('div',keys.map(p=>data.claims.rows[r.index][p[1]].slice(0,80)).join(' · '));
  const ref=r.source==null?'':' · R'+(r.source+1);
  label.append(node('small',tr('Claim line ','待核验表第 ')+data.claims.lines[r.index]+tr('',' 行')+ref));
  const why=node('div','');
  const suggest=r.status!=='COMPLETE'&&r.suggestion!=null&&r.suggestion!==r.source?' · '+tr('Try R','建议改用 R')+(r.suggestion+1):'';
  why.append(node('strong',explanation(r)+suggest,r.status==='COMPLETE'?'':'exception'),node('small',r.code));
  record.append(label,why);output.append(record)
 }
 el('download').hidden=false
}
async function run(){
 clear();const ticket=seq,t=tr;
 try{
  if(el('value').value===''||el('unit').value==='?'||el('ref').value==='?')throw Error(t('Confirm ambiguous fields first.','请先确认数值、单位和引用列。'));
  const pair=i=>{const v=el('map'+i).value;if(v==='')throw Error(t('Choose the claim field for ','请选择对应列 · ')+data.source.columns[i]);return [Number(i),Number(v)]};
  const keys=data.source.columns.flatMap((_,i)=>el('key'+i).checked?[pair(i)]:[]);
  const opts={keys,value:pair(el('value').value),unit:el('unit').value?pair(el('unit').value):null,citation:el('ref').value?Number(el('ref').value):null,requireCompleteCoverage:el('all').checked};
  const report=await OmniAgent.auditTables({...data,...opts});
  if(ticket!==seq)return;
  options=opts;state=report;results();
  el('result').scrollIntoView({block:'start'})
 }catch(e){if(ticket===seq)el('result').textContent=error(e)}
}
function render(){
 const t=tr;
 const saved=el('panel')&&!el('panel').hidden?Object.fromEntries([...el('panel').querySelectorAll('input,select')].map(n=>[n.id,n.type==='checkbox'?n.checked:n.value])):null;
 host.innerHTML='<div class="csvTitle"><h2>'+t('Compare two CSVs','对照两张 CSV')+'</h2><a id="csv-back" href="#sales">'+t('← Back to examples','← 返回场景示例')+'</a></div>'+
 '<p>'+t('Files stay in this tab. No uploads or model calls. Use UTF-8 CSV or TSV up to 1 MiB, 2,000 data rows and 32 columns per file.','仅在当前页面内存中处理，不上传，不调用模型。每张 UTF-8 CSV 或 TSV 限 1 MiB、2000 行数据和 32 列。')+'</p>'+
 '<div class="pair">'+kinds.map((k,i)=>'<div class="well"><h3><label for="csv-'+k+'">'+(i?t('2 · Claims','2 · 待核验表'):t('1 · Source','1 · 原始数据'))+'</label></h3>'+
 '<input type="file" id="csv-'+k+'" accept=".csv,.tsv"><label for="csv-'+k+'text">'+t('Or paste a table with headers','或粘贴含表头的表格')+'</label>'+
 '<textarea id="csv-'+k+'text" rows="3"></textarea><nav><button id="csv-'+k+'paste">'+t('Use pasted data','使用粘贴内容')+'</button><button id="csv-'+k+'template">'+t('Download template','下载模板')+'</button></nav><small role="status" id="csv-'+k+'name"></small></div>').join('')+'</div>'+
 '<div id="csv-panel" hidden><h3>'+t('3 · Confirm the column mapping','3 · 确认列对应关系')+'</h3><p>'+t('Select the source value and unit. Tick every other condition that identifies a row. Review suggested aliases before checking.','先选原表数值和单位。勾选能定位记录的其他条件，再确认待核验表的对应列。近义表头只作建议。')+'</p><nav>'+
 ['value','unit','ref'].map((k,i)=>'<label>'+[t('Source value','原表数值'),t('Source unit','原表单位'),t('Claim reference','待核验表引用列')][i]+' <select id="csv-'+k+'"></select></label>').join('')+
 '</nav><div id="csv-fields"></div><p id="csv-hint" role="status"></p><label><input type="checkbox" id="csv-all"> '+t('Require every source group once','要求完整覆盖，每个原表组合提交一次')+'</label>'+
 '<small>'+t('R1 means the first data row. With no reference column only the selected fields are checked. Coverage counts submitted groups even if a value is wrong.','R1 表示第一条数据。未选引用列时只核对选定字段。覆盖按提交过的条件组合计数，数值出错也算已提交。')+'</small><nav><button class="primary" id="csv-run">'+t('Check locally','本地核验')+'</button><button id="csv-download" hidden>'+t('Save JSON','导出 JSON')+'</button></nav></div><div id="csv-result" role="status"></div>';
 for(const k of kinds){
  const file=el(k),input=el(k+'text'),claim=k==='claims';
  const grid=t(['Region,Quarter,Revenue,Unit','East,Q1,120,¥10k','South,Q1,80,¥10k','East,Q2,120,¥10k'],['地区,季度,销售额,单位','华东,一季度,120,万元','华南,一季度,80,万元','华东,二季度,120,万元']);
  const template=grid.map((s,i)=>s+(claim?','+(i?'R'+i:t('Ref','引用')):'')).join('\r\n');
  input.placeholder=template;input.value=texts[k]||'';
  input.oninput=()=>{invalidate(k);texts[k]=input.value;file.value=''};
  el(k+'paste').onclick=()=>load(k);
  el(k+'template').onclick=()=>download(k+'.csv','\uFEFF'+template,'text/csv;charset=utf-8');
  file.onchange=()=>{if(file.files[0])load(k,file.files[0])};
  file.parentElement.ondragover=e=>e.preventDefault();
  file.parentElement.ondrop=e=>{e.preventDefault();if(e.dataTransfer.files[0]){file.value='';load(k,e.dataTransfer.files[0])}};
  filename(k);if(pending[k])el(k+'name').textContent=error(pending[k]);
 }
 mapping(saved);
 el('panel').onchange=()=>{clear();roles()};
 el('run').onclick=run;
 if(state)results();
 el('download').onclick=()=>{if(state)download('audit.json',JSON.stringify(state,null,2),'application/json')}
}
function route(){
 const local=location.hash==='#local';
 document.body.classList.toggle('own',local);
 if(local)window.scrollTo(0,0);
 else if(location.hash){const target=document.getElementById(location.hash.slice(1));if(target)target.scrollIntoView()}
}
render();route();addEventListener('hashchange',route);document.getElementById('lang').addEventListener('click',render);
})();
