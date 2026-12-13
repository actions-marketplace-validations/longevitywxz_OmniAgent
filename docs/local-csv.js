/* Local-only CSV / TSV audit, independent of the fixed walkthrough. */
(()=>{
const host=document.getElementById('local'),data={},el=id=>document.getElementById('csv-'+id);
let state,seq=0;
function label(a,b){return document.documentElement.lang.startsWith('zh')?b:a}
function clear(){seq++;state=null;el('download').hidden=true;el('result').replaceChildren()}
function select(id,columns,active,optional=false){
 const s=el(id);s.replaceChildren();
 if(optional)s.add(new Option('—',''));
 columns.forEach((c,i)=>s.add(new Option(c,String(i))));
 s.value=String(active);
}
function mapping(){
 const {source:s,claims:c}=data;
 if(!s||!c)return;
 const val=s.columns.findIndex(x=>/value|amount|accuracy|sales|latency|p95|数值|金额|销售额|准确率|延迟/i.test(x));
 const u=s.columns.findIndex(x=>/^(units?|currency|单位|币种)$/i.test(x));
 const v=val>=0?val:s.columns.length-1-(u===s.columns.length-1);
 const ref=c.columns.findIndex(x=>/^(ref|reference|citation|引用|来源行)$/i.test(x));
 select('value',s.columns,v);select('unit',s.columns,u<0?'':u,true);select('ref',c.columns,ref<0?'':ref,true);
 const fields=el('fields');fields.replaceChildren();
 s.columns.forEach((name,i)=>{
  const line=document.createElement('label'),k=document.createElement('input'),m=document.createElement('select');
  k.type='checkbox';k.id='csv-key'+i;k.checked=i!==u&&i!==v;
  m.id='csv-map'+i;line.append(k,' '+name+' → ',m);fields.append(line);
  const other=c.columns.indexOf(name);select('map'+i,c.columns,other<0?'':other,true)
 });
 el('panel').hidden=false
}
async function load(file,key){
 if(!file)return;
 clear();el('panel').hidden=true;delete data[key];el(key+'name').textContent='';
 try{
  if(file.size>1048576)throw Error('1 MiB max');
  const body=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
  const d=OmniAgent.parseCSV(body,/\.tsv$/i.test(file.name)?'\t':',');
  data[key]=d;el(key+'name').textContent=file.name+' · '+d.rows.length;mapping()
 }catch(err){el('result').textContent=err.message}
}
function render(){
 const t=label;
 host.innerHTML='<h2>'+t('Check your own tables','用自己的表格核验')+'</h2><p>'+t('Local to this browser. Files stay in memory. UTF-8 CSV or TSV, up to 1 MiB each. No model.','仅在当前浏览器内存中解析，不上传，不调用模型。每份 UTF-8 CSV 或 TSV 限 1 MiB。')+'</p>'+
 '<div class="pair">'+['source','claims'].map((k,i)=>'<label class="well">'+(i?t('2 · Claims','2 · 待核验表'):t('1 · Source','1 · 原始数据'))+'<input type="file" id="csv-'+k+'" accept=".csv,.tsv"><small id="csv-'+k+'name"></small></label>').join('')+'</div>'+
 '<div hidden id="csv-panel"><p>'+t('Check the identity columns. Map each source field to its claim field.','勾选所有身份条件，在右侧选择待核验表中的对应列。')+'</p><div id="csv-fields"></div><nav>'+
 ['value','unit','ref'].map((k,i)=>'<label>'+[t('Value','数值'),t('Unit','单位'),t('Claim ref','引用列')][i]+' <select id="csv-'+k+'"></select></label>').join('')+
 '<label><input type="checkbox" id="csv-all">'+t('Require full coverage','要求完整覆盖')+'</label></nav><p>'+t('Without a citation column, only the selected fields are checked. Without full coverage, only submitted rows count.','未选引用列时只检查字段。未要求完整覆盖时，仅核验已提交的行。')+'</p><button id="csv-run" class="primary">'+t('Check locally','本地核验')+'</button></div><div class="scroll" id="csv-result" role="status"></div><button id="csv-download" hidden>'+t('Save JSON','导出 JSON')+'</button>';
 for(const k of ['source','claims']){
  const x=el(k);x.onchange=()=>load(x.files[0],k);
  x.parentElement.ondragover=e=>e.preventDefault();
  x.parentElement.ondrop=e=>{e.preventDefault();load(e.dataTransfer.files[0],k)};
  if(data[k])el(k+'name').textContent=data[k].rows.length+' '+t('rows','行')
 }
 mapping();el('panel').onchange=clear;
 el('run').onclick=async()=>{
  clear();const ticket=seq;
  try{
   const pair=i=>{const v=el('map'+i).value;if(v==='')throw Error(t('Choose a matching column','请选择对应列'));return [Number(i),Number(v)]};
   const keys=data.source.columns.flatMap((_,i)=>el('key'+i).checked?[pair(i)]:[]);
   const x=await OmniAgent.auditTables({...data,keys,value:pair(el('value').value),unit:el('unit').value?pair(el('unit').value):null,citation:el('ref').value?Number(el('ref').value):null,requireCompleteCoverage:el('all').checked});
   if(ticket!==seq)return;
   state=x;el('download').hidden=false;
   const output=el('result');output.textContent=(x.allowed?'✓ ':'! ')+x.code+' · '+x.rows.filter(r=>r.status==='COMPLETE').length+'/'+x.rows.length;
   const table=document.createElement('table');
   for(const r of x.rows){const tr=table.insertRow();for(const item of ['L'+r.line,r.code,r.source==null?'—':'R'+(r.source+1),r.suggestion==null?'':'→ R'+(r.suggestion+1),r.reason])tr.insertCell().textContent=item}
   output.append(table)
  }catch(err){el('result').textContent=err.message}
 };
 el('download').onclick=()=>{if(!state)return;const a=document.createElement('a');a.download='audit.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(state)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)}
}
render();document.getElementById('lang').addEventListener('click',render);
})();
