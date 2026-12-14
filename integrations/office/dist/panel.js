(function(root){
 'use strict';
 const el=id=>document.getElementById(id);
 let last=null, revision=0, verification=0;
 const reads={source:0,claims:0};

 function reset(message){
  last=null;
  verification++;
  el('download').disabled=true;
  el('result').textContent='';
  el('status').textContent=message;
 }
 function fail(error){reset(error.message||String(error))}
 function invalid(){reset('Input changed. Verify the actual current report again. / 请重新核验。')}
 function changed(which){
  reads[which]++;
  if(which==='claims')revision++;
  invalid();
 }
 function set(which,text){el(which).value=text;changed(which)}
 function settings(){
  return {
   keys:JSON.parse(el('keys').value),
   value:JSON.parse(el('value').value),
   unit:JSON.parse(el('unit').value),
   citation:el('citation').value||null,
   requireCompleteCoverage:el('complete').checked
  };
 }
 async function verify(){
  reset('Checking current inputs…');
  const token=verification;
  try{
   const source=OAIntegration.table(el('source').value),claims=OAIntegration.table(el('claims').value);
   const result=await OmniAgent.auditTables({source:source.csv,claims:claims.csv,...settings()});
   if(token!==verification)return null;
   last={result,source:el('source').value,claims:el('claims').value};
   el('status').textContent=(result.allowed?'Selected fields verified':'Review required')+' · '+result.code;
   el('result').textContent=JSON.stringify({...result,input_scope:{source:source.scope,claims:claims.scope,other_prose:'not verified'}},null,2);
   el('download').disabled=false;
   return result;
  }catch(error){
   if(token===verification)fail(error);
   return null;
  }
 }
 for(const which of ['source','claims']){
  el(which).addEventListener('input',()=>changed(which));
  el(which+'-file').addEventListener('change',async event=>{
   const file=event.target.files[0];
   if(!file)return;
   event.target.value='';
   set(which,'');
   const token=reads[which];
   try{
    if(file.size>1048576)throw Error('At most 1 MiB per CSV/TSV.');
    const text=await file.text();
    if(token===reads[which])set(which,text);
   }catch(error){if(token===reads[which])fail(error)}
  });
 }
 for(const id of ['keys','value','unit','citation','complete'])el(id).addEventListener('input',invalid);
 el('verify').addEventListener('click',verify);
 el('download').disabled=true;
 el('download').addEventListener('click',()=>{
  if(!last){fail(Error('Verify current inputs first.'));return}
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([el('result').textContent],{type:'application/json'}));
  a.download='omniagent-local-audit.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
 });
 root.OAPanel={set,verify,fail,last:()=>last,get claimsRevision(){return revision}};
})(globalThis);
