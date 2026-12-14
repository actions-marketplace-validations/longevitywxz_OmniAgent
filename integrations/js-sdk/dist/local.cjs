(function(root){
'use strict';
const MAX=1048576,MISSING=new Set(['','n/a','na','nan','null','none','unknown','not available','not applicable','?','-','--','—','未知','缺失','未提供']);
function fail(code,message){const error=/** @type {Error & {code?:string}} */(new Error(message));error.code=code;throw error}
function missing(value){return MISSING.has(value.trim().toLowerCase())}
function value(raw){
 if(missing(raw))return null;
 if(/^[+-]?[0-9]+(?:\.[0-9]+)?$/.test(raw)){
  let body=raw.replace(/^[+-]/,''),[whole,fraction='']=body.split('.');
  if(whole.length>128||fraction.length>128)return null;
  whole=whole.replace(/^0+(?=\d)/,'');fraction=fraction.replace(/0+$/,'');
  return 'n:'+(raw[0]==='-'&&(whole!=='0'||fraction)?'-':'')+whole+(fraction?'.'+fraction:'')
 }
 const compact=raw.replace(/\s/g,'');
 if(/^[+\-−]?(nan|inf|infinity)$/i.test(compact)||/^[+\-−]?(?:[0-9][0-9.,]*|\.[0-9]+)(?:[eE][+\-−]?[0-9]+|[xX×*·]10\^?[+\-−]?[0-9]+)?$/.test(compact)||/^\([0-9.,]+\)$/.test(compact))return null;
 return 't:'+raw
}
function parseCSV(text,delimiter=','){
 if(typeof text!=='string'||!text||new TextEncoder().encode(text).length>MAX||text.includes('\0'))fail('INVALID_CSV','Use nonempty UTF-8 CSV/TSV up to 1 MiB, without NUL.');
 if(![',','\t'].includes(delimiter))fail('INVALID_DELIMITER','Delimiter must be comma or tab.');
 text=text.replace(/^\uFEFF/,'');const records=[],positions=[];let row=[],cell='',quoted=false,closed=false,wasQuoted=false,line=1,start=1;
 function field(){row.push(cell);cell='';closed=false;wasQuoted=false;if(row.length>32)fail('TABLE_LIMIT','At most 32 columns are supported.')}
 function record(){if(!row.length&&!cell&&!wasQuoted){records.push([])}else{field();records.push(row)}positions.push(start);row=[];if(records.length>2001)fail('TABLE_LIMIT','At most 2000 data rows are supported.')}
 for(let i=0;i<text.length;i++){
  const c=text[i];
  if(quoted){if(c==='"'){if(text[i+1]==='"'){cell+='"';i++}else{quoted=false;closed=true}}else if(c==='\r'){cell+=c;if(text[i+1]==='\n'){cell+='\n';i++}line++}else{cell+=c;if(c==='\n')line++}continue}
  if(c===delimiter){field();continue}
  if(c==='\n'||c==='\r'){record();if(c==='\r'&&text[i+1]==='\n')i++;line++;start=line;continue}
  if(closed)fail('INVALID_CSV','Unexpected content after a quoted field.');
  if(c==='"'){if(cell)fail('INVALID_CSV','Quote must begin a field.');quoted=true;wasQuoted=true}else cell+=c
 }
 if(quoted)fail('INVALID_CSV','Unclosed quoted field.');
 if(row.length||cell||wasQuoted)record();
 if(records.length<2)fail('EMPTY_TABLE','A header and at least one data row are required.');
 const columns=records.shift(),rows=records;positions.shift();
 if(!columns.length||columns.some(c=>!c.trim()||c.length>128))fail('INVALID_HEADER','Headers must be nonempty and at most 128 characters.');
 const names=columns.map(c=>c.trim().toLowerCase().replace(/ß/g,'ss').replace(/ς/g,'σ'));
 if(new Set(names).size!==names.length)fail('DUPLICATE_HEADER','Duplicate or ambiguous headers.');
 if(rows.some(r=>r.length!==columns.length))fail('ROW_WIDTH','Every row must have exactly the header width, including blank rows.');
 return {columns,rows,lines:positions}
}
function serialize(table){
 if(!table||!Array.isArray(table.columns)||!Array.isArray(table.rows)||table.rows.some(r=>!Array.isArray(r))||[table.columns,...table.rows].some(r=>r.some(c=>typeof c!=='string')))fail('INVALID_TABLE','Table columns and cells must be strings.');
 return [table.columns,...table.rows].map(r=>r.map(c=>/[",\r\n]/.test(c)?'"'+c.replace(/"/g,'""')+'"':c).join(',')).join('\r\n')+'\r\n'
}
function delimiter(text){
 let quote=false,comma=0,tab=0;
 for(let i=0;i<text.length;i++){const c=text[i];if(c==='"'){if(quote&&text[i+1]==='"'){i++;continue}quote=!quote}else if(!quote){if(c==='\r'||c==='\n')break;if(c===',')comma++;if(c==='\t')tab++}}
 if(comma&&tab)fail('AMBIGUOUS_DELIMITER','Specify a parsed CSV/TSV table when the header is ambiguous.');return tab?'\t':','
}
function normalize(input){const original=typeof input==='string',text=original?input:serialize(input);return {text,table:parseCSV(text,original?delimiter(text):','),scope:original?'utf8-input-text':'canonical-table'}}
async function sha(text){if(!root.crypto?.subtle)fail('CRYPTO_REQUIRED','Web Crypto is required for source digests. Use HTTPS, localhost or a modern Node runtime.');const bytes=await root.crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));return [...new Uint8Array(bytes)].map(x=>x.toString(16).padStart(2,'0')).join('')}
function column(input,columns){const n=typeof input==='string'?columns.indexOf(input):input;if(!Number.isInteger(n)||n<0||n>=columns.length)fail('INVALID_MAPPING','Select an existing header name or zero-based column index.');return n}
function reference(raw,length){if(!/^(?:R)?[1-9][0-9]*$/.test(raw)||raw.replace(/^R/,'').length>4)return null;const n=Number(raw.replace(/^R/,''));return n<=length?n-1:null}
async function auditTables(options){
 if(!options||typeof options!=='object'||Array.isArray(options))fail('INVALID_INPUT','Use an options object.');
 const allowed=new Set(['source','claims','keys','value','unit','citation','requireCompleteCoverage']);if(Object.keys(options).some(k=>!allowed.has(k)))fail('INVALID_INPUT','Unknown audit option.');
 const src=normalize(options.source),ans=normalize(options.claims),source=src.table,claims=ans.table;
 function pair(p){if(!Array.isArray(p)||p.length!==2)fail('INVALID_MAPPING','A mapping is [sourceColumn, claimColumn].');return [column(p[0],source.columns),column(p[1],claims.columns)]}
 if(!Array.isArray(options.keys)||!options.keys.length||options.keys.length>30)fail('INVALID_MAPPING','At least one identity/condition mapping is required.');
 const keys=options.keys.map(pair),metric=pair(options.value),unit=options.unit==null?null:pair(options.unit),citation=options.citation==null?null:column(options.citation,claims.columns);
 const selected=[...keys,metric,...(unit?[unit]:[])];for(const side of [0,1])if(new Set(selected.map(p=>p[side])).size!==selected.length)fail('INVALID_MAPPING','Key, value and unit columns must be distinct.');
 if(citation!==null&&selected.some(p=>p[1]===citation))fail('INVALID_MAPPING','The reference column cannot be reused.');
 if(options.requireCompleteCoverage!==undefined&&typeof options.requireCompleteCoverage!=='boolean')fail('INVALID_INPUT','requireCompleteCoverage must be a boolean.');
 const complete=options.requireCompleteCoverage===true;
 const [sourceSha,claimsSha]=await Promise.all([sha(src.text),sha(ans.text)]),groups=new Map(),badSource=[];
 source.rows.forEach((r,i)=>{const fields=keys.map(p=>r[p[0]]);if(fields.some(missing)){badSource.push(i);return}const key=JSON.stringify(fields),finger=[value(r[metric[0]]),unit?r[unit[0]]:null];let g=groups.get(key);if(!g){g={first:i,count:0,finger,partial:null,unsupported:null,conflict:null};groups.set(key,g)}g.count++;
  if(missing(r[metric[0]])||(unit&&missing(r[unit[0]]))){if(g.partial===null)g.partial=i}else if(finger[0]===null){if(g.unsupported===null)g.unsupported=i}else if((finger[0]!==g.finger[0]||finger[1]!==g.finger[1])&&g.conflict===null)g.conflict=i;
 });
 const evidence={},seen=new Set(),coverageIssues=[],used=new Set(),sourceCols=[...new Set(selected.map(p=>p[0]))].sort((a,b)=>a-b),rows=[];
 function expose(i){if(!evidence[i])evidence[i]=sourceCols.map(col=>({sha:sourceSha,row:i,col,raw:source.rows[i][col],line:source.lines[i]}));return i}
 for(let index=0;index<claims.rows.length;index++){
  const r=claims.rows[index],identity=keys.map(p=>r[p[1]]),key=JSON.stringify(identity),g=identity.some(missing)?null:groups.get(key),auto=g?.first??null;
  const chosen=citation===null?auto:reference(r[citation],source.rows.length),row={index,status:null,code:null,reason:null,source:chosen,suggestion:null,line:claims.lines[index],citations:[]};
  const clean=g&&g.partial===null&&g.unsupported===null&&g.conflict===null;
  if(clean&&value(r[metric[1]])!==null&&value(r[metric[1]])===g.finger[0]&&(!unit||(!missing(r[unit[1]])&&r[unit[1]]===g.finger[1])))row.suggestion=auto;
  function finish(status,code,reason,witness=[]){row.status=status;row.code=code;row.reason=reason;row.citations=[...new Set([...(chosen===null?[]:[chosen]),...(row.suggestion===null?[]:[row.suggestion]),...witness])].map(expose);rows.push(row)}
  if(identity.some(missing)){row.suggestion=null;finish('INCOMPLETE','CLAIM_KEY_MISSING','A required identity or condition is empty or unknown.');continue}
  used.add(key);
  if(complete&&seen.has(key)){row.suggestion=null;finish('INCOMPLETE','DUPLICATE_ITEM','The same required identity is submitted more than once.');continue}seen.add(key);
  if(chosen===null){finish('INCOMPLETE',citation===null?'KEY_NOT_FOUND':'CITATION_INVALID',citation===null?'No exact source identity/condition group was found.':'The explicit reference must be an in-range one-based integer or R1.');continue}
  const mismatch=keys.find(p=>missing(source.rows[chosen][p[0]])||source.rows[chosen][p[0]]!==r[p[1]]);
  if(mismatch){finish('INCOMPLETE','CITATION_KEY_MISMATCH','Field '+source.columns[mismatch[0]]+' requires '+JSON.stringify(r[mismatch[1]].slice(0,80))+'; cited row has '+JSON.stringify(source.rows[chosen][mismatch[0]].slice(0,80))+'.');continue}
  if(g.partial!==null){row.suggestion=null;finish('INCOMPLETE','GROUP_MEASUREMENT_MISSING','A same-key source row has a missing value or required unit.',[g.first,g.partial]);continue}
  if(g.unsupported!==null){row.suggestion=null;finish(g.count>1?'CONFLICT':'INCOMPLETE','SOURCE_VALUE_UNSUPPORTED','Source numeric format or precision is unsupported.',[g.first,g.unsupported]);continue}
  if(g.conflict!==null){row.suggestion=null;finish('CONFLICT','GROUP_CONFLICT','Same-key source values or units conflict.',[g.first,g.conflict]);continue}
  if(missing(r[metric[1]])){finish('INCOMPLETE','CLAIM_VALUE_MISSING','The submitted value is missing.');continue}
  if(unit&&missing(r[unit[1]])){finish('INCOMPLETE','CLAIM_UNIT_MISSING','The submitted unit is missing.');continue}
  if(unit&&r[unit[1]]!==source.rows[chosen][unit[0]]){finish('OUTPUT_MISMATCH','UNIT_MISMATCH','Expected original unit '+JSON.stringify(source.rows[chosen][unit[0]].slice(0,80))+'. No conversion is applied.');continue}
  if(value(r[metric[1]])===null||value(r[metric[1]])!==g.finger[0]){finish('OUTPUT_MISMATCH','VALUE_MISMATCH','Expected exact original value '+JSON.stringify(source.rows[chosen][metric[0]].slice(0,80))+'.');continue}
  finish('COMPLETE','MATCH','Selected identity, conditions, value and unit match the source.')
 }
 if(complete){if(badSource.length)coverageIssues.push({code:'SOURCE_KEY_MISSING',rows:badSource});const missingKeys=[...groups.keys()].filter(k=>!used.has(k)).map(k=>JSON.parse(k));if(missingKeys.length)coverageIssues.push({code:'MISSING_ITEM',keys:missingKeys})}
 const passed=rows.filter(r=>r.status==='COMPLETE').length,ok=passed===rows.length&&!coverageIssues.length;
 return {version:'0.10.0',scope:'local-csv-basic',allowed:ok,code:rows.find(r=>r.status!=='COMPLETE')?.code||coverageIssues[0]?.code||'MATCH',rows,evidence,source_sha:sourceSha,claims_sha:claimsSha,source_columns:source.columns,claim_columns:claims.columns,sha_scope:{source:src.scope,claims:ans.scope},coverage:{mode:complete?'complete-source-key-groups':'submitted-rows',issues:coverageIssues,unresolved_source_rows:badSource,unchecked_source_groups:[...groups.keys()].filter(k=>!used.has(k)).length},summary:{total:rows.length,passed,rejected:rows.length-passed}}
}
const api=Object.freeze({version:'0.10.0',parseCSV,auditTables});if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.OmniAgent=api;
})(globalThis);
