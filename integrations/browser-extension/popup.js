'use strict';
document.getElementById('capture').addEventListener('click',async()=>{
 // Revoke the previous report immediately, even if the tab read fails.
 OAPanel.set('claims','');
 const revision=OAPanel.claimsRevision;
 try{
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  if(revision!==OAPanel.claimsRevision)return;
  if(!tab?.id)throw Error('Select a normal web tab first.');
  const results=await chrome.scripting.executeScript({
   target:{tabId:tab.id},func:()=>String(window.getSelection()?.toString()||'')
  });
  if(revision!==OAPanel.claimsRevision)return;
  const text=results[0]?.result;
  if(!text?.trim())throw Error('Select a structured report table/CSV on the page first. No whole-page capture is performed.');
  OAPanel.set('claims',text);
 }catch(error){if(revision===OAPanel.claimsRevision)OAPanel.fail(error)}
});
