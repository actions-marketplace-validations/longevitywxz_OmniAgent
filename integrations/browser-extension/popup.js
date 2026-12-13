'use strict';
document.getElementById('capture').addEventListener('click',async()=>{try{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(!tab?.id)throw Error('Select a normal web tab first.');
 const results=await chrome.scripting.executeScript({target:{tabId:tab.id},func:()=>String(window.getSelection()?.toString()||'')});
 const text=results[0]?.result;if(!text?.trim())throw Error('Select a structured report table/CSV on the page first. No whole-page capture is performed.');
 OAPanel.set('claims',text);
}catch(error){OAPanel.fail(error)}});
