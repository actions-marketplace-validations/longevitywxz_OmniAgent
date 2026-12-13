'use strict';
const vscode=require('vscode'),core=require('./oa-browser.cjs'),{table}=require('./ui-core.cjs');
function activate(context){const diagnostics=vscode.languages.createDiagnosticCollection('omniagent');context.subscriptions.push(diagnostics);
 context.subscriptions.push(vscode.commands.registerCommand('omniagent.verifyEvidence',async()=>{try{
  const editor=vscode.window.activeTextEditor;if(!editor)throw Error('Open a structured report CSV/TSV or Markdown table.');
  const selected=await vscode.window.showOpenDialog({canSelectMany:false,filters:{'Source evidence':['csv','tsv']}});if(!selected?.length)return;
  const raw=new TextDecoder('utf-8',{fatal:true}).decode(await vscode.workspace.fs.readFile(selected[0]));
  const mappingText=await vscode.window.showInputBox({prompt:'Host mapping JSON: keys, value, optional unit and citation',value:'{"keys":[["model","model"],["version","version"]],"value":["accuracy","accuracy"],"citation":"ref"}'});if(mappingText===undefined)return;
  const mapping=JSON.parse(mappingText);if(Object.keys(mapping).some(k=>!['keys','value','unit','citation','requireCompleteCoverage'].includes(k)))throw Error('Unknown mapping field.');
  const document=editor.document,text=document.getText(),parsed=table(text);
  const result=await core.auditTables({source:raw,claims:parsed.csv,...mapping});
  if(document.getText()!==text)throw Error('The document changed while checking. Run verification again.');
  const markers=result.rows.filter(row=>row.status!=='COMPLETE').map(row=>{
   const line=Math.max(0,(parsed.lines?.[row.index]||row.line)-1),range=document.lineAt(Math.min(line,document.lineCount-1)).range;
   const diagnostic=new vscode.Diagnostic(range,row.reason+(row.suggestion===null?'':' Suggested source record R'+(row.suggestion+1)),vscode.DiagnosticSeverity.Error);diagnostic.code=row.code;diagnostic.source='OmniAgent';return diagnostic;
  });
  diagnostics.set(document.uri,markers);
  vscode.window.showInformationMessage('OmniAgent: '+result.summary.passed+'/'+result.summary.total+' selected table rows verified. Other prose and unselected fields are not checked.');
 }catch(error){vscode.window.showErrorMessage('OmniAgent: '+error.message)}}));
}
function deactivate(){}
module.exports={activate,deactivate};
