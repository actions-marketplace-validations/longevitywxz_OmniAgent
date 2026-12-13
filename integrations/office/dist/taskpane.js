'use strict';
let host=null,capturedClaims=null;
if(globalThis.Office)Office.onReady(info=>{host=info.host});
async function capture(which){
 if(!globalThis.Office)throw Error('Open this add-in inside Excel or Word. Browser preview has no Office host.');
 if(host===Office.HostType.Excel){await Excel.run(async context=>{const range=context.workbook.getSelectedRange();range.load('text,address');range.worksheet.load('name');await context.sync();const csv=OAIntegration.csv(range.text);OAPanel.set(which,csv);if(which==='claims')capturedClaims={host,address:range.address.slice(range.address.lastIndexOf('!')+1),sheet:range.worksheet.name,csv}})}
 else if(host===Office.HostType.Word){await Word.run(async context=>{const range=context.document.getSelection();range.load('text');range.tables.load('items');await context.sync();if(!range.text.trim())throw Error('Select a table or structured CSV/TSV/Markdown text in Word.');if(range.tables.items.length>1)throw Error('Select exactly one Word table.');let text=range.text;if(range.tables.items.length===1){const table=range.tables.items[0];table.load('values');await context.sync();text=OAIntegration.csv(table.values)}OAPanel.set(which,text);if(which==='claims')capturedClaims={host,text:range.text}})}
 else throw Error('Open this add-in inside Excel or Word. Browser preview does not provide Office APIs.');
}
for(const which of ['source','claims'])document.getElementById('capture-'+which).addEventListener('click',()=>capture(which).catch(OAPanel.fail));
document.getElementById('annotation').addEventListener('click',async()=>{try{
 const last=OAPanel.last();if(!last||!capturedClaims||last.claims!==/** @type {HTMLTextAreaElement} */(document.getElementById('claims')).value)throw Error('Capture the report from Office, verify it, and keep its content unchanged before commenting.');
 const rejected=last.result.rows.filter(row=>row.status!=='COMPLETE');if(!rejected.length)throw Error('No rejected rows to annotate.');
 if(host===Office.HostType.Excel){if(!Office.context.requirements.isSetSupported('ExcelApi','1.10'))throw Error('ExcelApi 1.10 is required for comments.');await Excel.run(async context=>{const range=context.workbook.worksheets.getItem(capturedClaims.sheet).getRange(capturedClaims.address);range.load('text');await context.sync();if(OAIntegration.csv(range.text)!==capturedClaims.csv)throw Error('The worksheet changed; capture and verify again.');for(const row of rejected)context.workbook.comments.add(range.getCell(row.index+1,0),row.code+': '+row.reason,Excel.ContentType.plain);await context.sync()})}
 else if(host===Office.HostType.Word){await Word.run(async context=>{const selection=context.document.getSelection();selection.load('text');await context.sync();if(selection.text!==capturedClaims.text)throw Error('The selection changed; capture and verify again.');if(typeof selection.insertComment!=='function')throw Error('This Word version does not support selection comments.');selection.insertComment('OmniAgent selected-table review:\n'+rejected.map(row=>'Row '+(row.index+1)+' '+row.code+': '+row.reason).join('\n'));await context.sync()})}
 document.getElementById('status').textContent='Local review comments added. Original report values were not rewritten.';
}catch(error){OAPanel.fail(error)}});
