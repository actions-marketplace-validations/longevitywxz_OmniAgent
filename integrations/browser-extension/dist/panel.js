(function(root){'use strict';const el=id=>document.getElementById(id);let last=null;
function fail(error){el('status').textContent=error.message||String(error)}
function invalid(){last=null;el('status').textContent='Input changed. Verify the actual current report again. / 请重新核验。';el('result').textContent=''}
function set(which,text){el(which).value=text;invalid()}
function settings(){return {keys:JSON.parse(el('keys').value),value:JSON.parse(el('value').value),unit:JSON.parse(el('unit').value),citation:el('citation').value||null,requireCompleteCoverage:el('complete').checked}}
async function verify(){try{const source=OAIntegration.table(el('source').value),claims=OAIntegration.table(el('claims').value);const result=await OmniAgent.auditTables({source:source.csv,claims:claims.csv,...settings()});last={result,source:el('source').value,claims:el('claims').value};el('status').textContent=(result.allowed?'Selected fields verified':'Review required')+' · '+result.code;el('result').textContent=JSON.stringify({...result,input_scope:{source:source.scope,claims:claims.scope,other_prose:'not verified'}},null,2);return result}catch(error){last=null;fail(error);return null}}
for(const which of ['source','claims']){el(which).addEventListener('input',invalid);el(which+'-file').addEventListener('change',async event=>{try{const file=event.target.files[0];if(!file)return;invalid();if(file.size>1048576)throw Error('At most 1 MiB per CSV/TSV.');set(which,await file.text())}catch(error){fail(error)}})}
for(const id of ['keys','value','unit','citation','complete'])el(id).addEventListener('input',invalid);
el('verify').addEventListener('click',verify);
el('download').addEventListener('click',()=>{if(!last){fail(Error('Verify current inputs first.'));return}const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([el('result').textContent],{type:'application/json'}));a.download='omniagent-local-audit.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)});
root.OAPanel={set,verify,fail,last:()=>last};
})(globalThis);
