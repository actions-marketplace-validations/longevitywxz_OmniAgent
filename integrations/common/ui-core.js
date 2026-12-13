(function(root){'use strict';
function csv(rows){return rows.map(r=>r.map(v=>{const s=String(v??'');return /[",\r\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s}).join(',')).join('\r\n')+'\r\n'}
function table(text){
 const lines=text.split(/\r?\n/);const found=[];
 const cells=s=>s.trim().replace(/^\|/,'').replace(/\|$/,'').split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,'|'));
 for(let i=0;i<lines.length-1;i++){const header=cells(lines[i]),rule=cells(lines[i+1]);if(!lines[i].includes('|')||header.length!==rule.length||!rule.every(c=>/^:?-{3,}:?$/.test(c)))continue;
  const rows=[header],positions=[];i+=2;while(i<lines.length&&lines[i].trim()&&lines[i].includes('|')){rows.push(cells(lines[i]));positions.push(i+1);i++}found.push({csv:csv(rows),lines:positions});
 }
 if(found.length>1)throw Error('Select exactly one structured Markdown table; other prose is not checked.');
 if(found.length)return {...found[0],scope:'selected-markdown-table'};
 return {csv:text,lines:null,scope:'selected-csv-or-tsv'}
}
const api={csv,table};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.OAIntegration=api;
})(globalThis);
