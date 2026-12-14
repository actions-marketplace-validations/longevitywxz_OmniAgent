/* Two separate review sessions, then a third session to compare signed votes.
   Signatures use ephemeral, self-issued keys. Identity is always unverified. */
'use strict';
window.makeBallotDesk=({L,choices,exact,tiles,frac,validText,readFile,evalIds,evalFamilies,state,redraw})=>{
 const protocol='oa-blind-review/v1';
 const inputs=['task','family','purpose','permission','version','code','evidence','a','b','reviews'];
 const outcomes=['a','b','both_bad','equal','unsure'];
 const alias=s=>typeof s==='string'&&/^[a-zA-Z0-9_-]{1,32}$/.test(s);
 const norm=s=>s.normalize('NFKC').trim().toLowerCase();
 const label=c=>({a:'A',b:'B',both_bad:L('均差','Both poor'),equal:L('等价','Equivalent'),unsure:L('待补依据','Need evidence')})[c];
 const direction=v=>v.order==='BA'?({a:'b',b:'a'}[v.choice]||v.choice):v.choice;
 const enc=new TextEncoder();
 const bytes=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
 const fromHex=(s,n)=>{
  if(typeof s!=='string'||s.length!==n*2||!/^[a-f0-9]+$/.test(s))throw Error();
  return Uint8Array.from(s.match(/../g),v=>parseInt(v,16));
 };
 const digest=async x=>bytes(await crypto.subtle.digest('SHA-256',enc.encode(JSON.stringify(x))));
 const keyType={name:'ECDSA',namedCurve:'P-256'};
 const signatureType={name:'ECDSA',hash:'SHA-256'};
 const demo=[
  ['practice-1','Q1 · North · 120 USD\nQ2 · North · 120 USD','Q1 · 120 USD [R2]','Q1 · 120 USD [R1]'],
  ['practice-2','Latency · build 8 · p95 · 48 ms','build 8 · p95 · 48 ms','build 8 · p95 · 48 s']
 ].map(([task,evidence,a,b])=>({task,evidence,a,b,author:'demo-writer',family:'fictional-exercise',permission:'local-only',purpose:'feedback',version:'practice-v1',code:'DEMO',reviews:[]}));
 let rows=[],allowed=[],fingerprints=[],session='',kind='',batch='',current=0,authorSet=new Set();
 let phase='review',reviewer='',assignment=[],picks=[],ballots=[],seal=null,busy=false,epoch=0,notice='',merged=false;
 const alerts={
  format:['导入失败。请检查许可、字段、用途、重复任务和候选内容。','Check permission, schema, purpose, duplicates and candidates.'],
  alias:['请用 1–32 位字母、数字、短横线或下划线作代号，作者和既有评阅人不得自评或重复投票。','Use a 1–32 character alias with letters, digits, dash or underscore. Authors and prior reviewers are excluded.'],
  invalid:['已拒绝票据。请核对输入内容、顺序、权限、范围、版本及签名。未添加本次票据。','Rejected batch. Check content, order, permissions, scope, versions and signatures. No new ballots added.'],
  duplicate:['票据重复、同一审核代号或相同签名密钥，未计入。','Duplicate ballot, reviewer or signing key. No votes added.'],
  incompatible:['评测用途发生变化。旧选择和票据已清空，请重新载入任务。','Evaluation scope changed. Selections cleared. Reload the tasks.'],
  seal:['未能签发。请使用支持 Web Crypto 的本机浏览器并重新加载。','Unable to sign. Reload in a localhost browser supporting Web Crypto.'],
  role:['本页已有个人选择，请在新会话加载同批材料进行汇总。','This page has personal votes. Use a fresh session to reconcile.']
 };
 function validate(file){
  if(!exact(file,['kind','rows'])||file.kind!=='real-traces'||!Array.isArray(file.rows)||!file.rows.length||file.rows.length>500)throw Error();
  const seen=new Set();
  for(const r of file.rows){
   if(!(exact(r,inputs)||exact(r,[...inputs,'author']))||
    ![r.task,r.family,r.version].every(x=>validText(x)&&!/[\u0000-\u001f]/.test(x))||seen.has(norm(r.task))||
    !['local-only','redistribution'].includes(r.permission)||!['evaluation','feedback'].includes(r.purpose)||
    (r.author!==undefined&&r.author!==''&&!alias(r.author))||
    !validText(r.code,60)||!/^[A-Z][A-Z0-9_]*$/.test(r.code)||r.code==='MATCH'||
    ![r.evidence,r.a,r.b].every(x=>validText(x,40000))||r.a===r.b||
    !Array.isArray(r.reviews)||r.reviews.length>20||
    r.reviews.some(v=>!exact(v,['reviewer','choice'])||!validText(v.reviewer)||!outcomes.includes(v.choice))||
    new Set(r.reviews.map(v=>norm(v.reviewer))).size!==r.reviews.length)throw Error();
   seen.add(norm(r.task));
  }
  return file.rows;
 }
 function scope(source){
  const groups=new Set([...evalFamilies].map(norm)),ids=new Set([...evalIds].map(norm));
  const permissions=new Map();
  for(const r of source){
   const family=norm(r.family);
   if(r.purpose==='evaluation')groups.add(family);
   if(permissions.has(family)&&permissions.get(family)!==r.permission)groups.add(family);
   permissions.set(family,r.permission);
  }
  return source.map(r=>!!r.author&&r.purpose==='feedback'&&!groups.has(norm(r.family))&&!ids.has(norm(r.task)));
 }
 const identityOK=s=>alias(s)&&!authorSet.has(norm(s));
 const passing=()=>allowed.flatMap((ok,i)=>ok?[i]:[]);
 const conflict=i=>ballots.length===2&&direction(ballots[0].votes[i])!==direction(ballots[1].votes[i]);
 const pending=i=>conflict(i)||direction(ballots[0].votes[i])==='unsure';
 function clear(){
  epoch++;busy=false;rows=[];allowed=[];authorSet.clear();batch='';fingerprints=[];kind='';session='';current=0;
  phase='review';reviewer='';assignment=[];picks=[];ballots=[];seal=null;notice='';merged=false;
 }
 function refreshScope(){
  if(rows.length&&JSON.stringify(scope(rows))!==JSON.stringify(allowed)){
   clear();notice='incompatible';if(!$('feedback').hidden)redraw();
  }
 }
 async function load(input,isDemo){
  clear();
  const token=epoch;
  busy=true;redraw();
  try{
   const source=isDemo?clone(demo):validate(await readFile(input));
   const version=state.version;
   if(!version||!crypto.subtle)throw Error();
   const marks=await Promise.all(source.map(r=>digest([protocol,r.task,r.family,r.purpose,r.permission,r.version,
    r.author||'',r.code,r.evidence,r.a,r.b,r.reviews.map(v=>[v.reviewer,v.choice])])));
   const mask=scope(source),type=isDemo?'demo':'real';
   const sum=await digest([protocol,version,type,marks,mask]);
   if(token!==epoch)return;
   if(JSON.stringify(mask)!==JSON.stringify(scope(source)))throw Error();
   rows=source;session=version;kind=type;fingerprints=marks;allowed=mask;batch=sum;
   for(const r of rows){
    if(r.author)authorSet.add(norm(r.author));
    r.reviews.forEach(v=>authorSet.add(norm(v.reviewer)));
   }
   current=Math.max(0,allowed.indexOf(true));
   const random=crypto.getRandomValues(new Uint8Array(rows.length));
   assignment=rows.map((_,i)=>isDemo?'AB':random[i]%2?'AB':'BA');
  }catch{if(token===epoch){clear();notice='format';redraw()}}
  finally{if(token===epoch){busy=false;redraw()}}
 }
 // Explicit canonical order. No input strings, model labels, prior choices or clear task IDs.
 const message=r=>enc.encode(JSON.stringify([r.protocol,r.version,r.pool,r.purpose,r.batch,r.reviewer,r.publicKey,
  r.votes.map(v=>[v.digest,v.order,v.choice])]));
 const fingerprint=r=>digest([new TextDecoder().decode(message(r)),r.signature]);
 const prints=new WeakMap();
 async function sign(){
  const key=await crypto.subtle.generateKey(keyType,false,['sign','verify']);
  const receipt={protocol,version:session,pool:kind,purpose:'feedback',batch,reviewer,
   publicKey:bytes(await crypto.subtle.exportKey('raw',key.publicKey)),votes:passing().map(i=>picks[i])};
  receipt.signature=bytes(await crypto.subtle.sign(signatureType,key.privateKey,message(receipt)));
  return receipt;
 }
 async function verify(r){
  const indices=passing();
  if(!indices.length||!exact(r,['protocol','version','pool','purpose','batch','reviewer','publicKey','votes','signature'])||
      r.protocol!==protocol||r.version!==session||r.pool!==kind||r.purpose!=='feedback'||r.batch!==batch||
      !identityOK(r.reviewer)||!Array.isArray(r.votes)||r.votes.length!==indices.length||
      r.votes.some((v,k)=>!exact(v,['digest','order','choice'])||v.digest!==fingerprints[indices[k]]||
        !['AB','BA'].includes(v.order)||!outcomes.includes(v.choice)))throw Error();
  const key=await crypto.subtle.importKey('raw',fromHex(r.publicKey,65),keyType,false,['verify']);
  if(!await crypto.subtle.verify(signatureType,key,fromHex(r.signature,64),message(r)))throw Error();
 }
 async function importVotes(files){
  if(!files.length||busy||phase!=='merge'||reviewer)return;
  const token=++epoch;
  busy=true;notice='';redraw();
  try{
   const incoming=await Promise.all(files.map(readFile));
   if(token!==epoch)return;
   const combined=[...ballots,...incoming];
   if(combined.length>2||new Set(combined.map(r=>norm(r.reviewer))).size!==combined.length||
      new Set(combined.map(r=>r.publicKey)).size!==combined.length)throw Error('duplicate');
   for(const r of incoming){
    await verify(r);
    prints.set(r,await fingerprint(r));
   }
   if(token===epoch){ballots=combined;merged=true}
  }catch(e){if(token===epoch)notice=e.message==='duplicate'?'duplicate':'invalid'}
  finally{if(token===epoch){busy=false;redraw()}}
 }
 function summary(){
  const n=passing().length,done=ballots.length===2;
  const matching=done?ballots[0].votes.filter((v,i)=>!pending(i)).length:0;
  const held=done?n-matching:0;
  return tiles([
   [kind==='demo'?L('虚构演示任务','Demo tasks'):L('申报任务 ID','Declared IDs'),rows.length],
   [L('来源家族','Families'),new Set(rows.map(r=>norm(r.family))).size],
   [L('可审 / 隔离','Eligible / isolated'),n+' / '+(rows.length-n)],
   [L('已收票 / 需要','Received / required'),ballots.length+' / 2'],
   [L('双审一致且非待补','Agreement excluding pending'),done?frac(matching,n):'—'],
   [L('冲突或待补','Unresolved'),done?held:'—'],
   [L('独立审核身份','Independent identity'),L('未认证','Unverified')],
   [L('训练金标','Training gold'),0]
  ])+'<p>'+L('候选顺序可换。审阅期间隐藏模型判定和已有意见。代号与临时签名不能证明是两位独立的人，合并结果仅供复核。','Swap candidate order freely. Model decisions and prior votes stay hidden. Aliases and temporary signatures cannot establish reviewer independence. Results require review.')+'</p>';
 }

 function taskView(){
  const r=rows[current];
  if(!r)return '';
  if(!allowed[current])return '<p id="isolated" class="warning">'+L('已隔离。请核查作者代号、评测用途、任务号或家族重叠，以及同家族的许可差异。','Isolated. Check author, evaluation scope, overlapping aliases or families, and mixed permissions.')+'</p>';
  const voted=!!picks[current];
  const lock=voted?' disabled':'';
  const [a,b]=assignment[current]==='AB'?[r.a,r.b]:[r.b,r.a];
  return '<h3>'+L('任务依据','Evidence')+'</h3><pre id="reviewEvidence">'+esc(r.evidence)+'</pre>'+
   '<div class="study-tools"><h3>'+L('两份候选','Candidates')+'</h3><button id="swapAB"'+lock+'>⇄ '+L('交换顺序','Swap order')+'</button></div>'+
   '<div class="lab-pair blind-pair">'+[a,b].map((text,i)=>'<div><b>'+(i?'B':'A')+'</b><pre id="candidate'+(i?'B':'A')+'">'+esc(text)+'</pre></div>').join('')+'</div>'+
   '<div class="toolbar"><label>'+L('审阅代号','Reviewer alias')+'<input type="text" id="judgeId" maxlength="32" autocomplete="off" spellcheck="false" value="'+esc(reviewer)+'" '+(reviewer?'readonly':'')+'></label>'+
   '<label>'+L('依据上方位置选择','Choose by display position')+'<select id="choice"'+lock+'><option value="">'+L('请选择','Choose')+'</option>'+choices(outcomes.map(k=>[k,label(k)]),'')+'</select></label>'+
   '<button class="go" id="judge"'+lock+'>'+L('确认这一票','Record this vote')+'</button></div>'+
   '<p id="reviewWarn" role="alert" class="bad"></p>'+
   (voted?'<p class="good">'+L('本题已锁定，先前选择不显示。','This vote is locked and hidden.')+'</p>':'');
 }
 function reviewView(){
  const n=passing().length,done=picks.filter(Boolean).length;
  return '<section class="ballot-work"><div class="study-tools"><label>'+L('任务','Task')+
   ' <select id="realChoose">'+choices(rows.map((r,i)=>[String(i),'#'+(i+1)+' · '+r.family+(allowed[i]?picks[i]?' ✓':'':' ⚠')]),String(current))+'</select></label>'+
   '<span>'+esc(rows[current].permission)+' · '+esc(rows[current].purpose)+'</span><b>'+done+' / '+n+'</b></div>'+
   taskView()+'<div class="ballot-action"><label><input id="voteRights" type="checkbox"> '+
   L('我有权在许可范围内为汇总导出无原文票据。','I may export this text-free ballot within the authorized review scope.')+'</label>'+
   '<button id="exportVotes" class="go" disabled>'+L('导出个人票据','Export ballot')+' ↓</button></div>'+
   (n&&done===n?'<p>'+L('全部已审。请保留票据，在另一个独立会话中汇总。','All reviewed. Save your ballot and reconcile in a separate session.')+'</p>':'')+
   (seal?'<small id="receiptSig">'+L('票据指纹 · 请经独立可信渠道核对','Ballot fingerprint · verify separately')+'<br>'+esc(seal.fingerprint)+'</small>':'')+'</section>';
 }
 function mergeView(){
  const n=ballots.length;
  return '<div class="ballot-work"><h3>'+L('核对两份独立票据','Reconcile two ballots')+'</h3><p>'+
   L('先载入与两位评阅人完全相同的输入，再选择两份票据。核对代号及指纹。未收齐前不显示个人选择。','Use the identical input as both reviewers. Select two ballots and verify their aliases and fingerprints. Choices stay hidden until both arrive.')+'</p>'+
   '<div class="toolbar"><button id="importVotes" class="go" '+(!passing().length||n===2?'disabled':'')+'>'+L('选择票据','Choose ballots')+' · '+n+'/2</button>'+
   '<input type="file" multiple hidden id="voteFiles" accept=".json"><button id="resetVotes">'+L('清空收票','Clear ballots')+'</button></div>'+
   '<div id="voteReceipts">'+ballots.map(r=>'<p>'+esc(r.reviewer)+'<br><code>'+prints.get(r)+'</code></p>').join('')+'</div>'+
   (n===2?'<div id="mergedDecisions"><p class="warning">'+L('已按输入中原始 A/B 顺序还原。分歧与待补必须交由独立人员复核，不按多数自动通过。','Selections are mapped to original A/B order. Disagreements and insufficient evidence require independent review. No automatic acceptance.')+'</p>'+
    passing().map((i,k)=>'<details class="ballot-result"><summary><b class="'+(pending(k)?'bad':'good')+'">'+
     (conflict(k)?L('冲突 · 待复核','Conflict · review'):pending(k)?L('待补依据','Need evidence'):L('选择一致','Agreement'))+'</b> · #'+(i+1)+' · '+
     ballots.map(r=>esc(r.reviewer)+' '+label(direction(r.votes[k]))).join(' / ')+'</summary><pre>'+esc(rows[i].evidence)+'</pre><p>A</p><pre>'+esc(rows[i].a)+'</pre><p>B</p><pre>'+esc(rows[i].b)+'</pre></details>').join('')+'</div>':'')+'</div>';
 }
 function render(){
  const host=$('realPanel');
  const ready=!!state.version&&!!crypto.subtle;
  host.innerHTML='<article class="lab-card"><div class="study-tools"><h2>'+L('两人独立审阅','Two independent reviews')+'</h2>'+
   (kind?'<b class="tier">'+(kind==='demo'?L('虚构演示','Fictional demo'):L('真实轨迹 · 来源自报','Real traces · declared'))+'</b>':'')+'</div>'+
   '<p>'+L('两人分别在独立页面中载入同一批材料，使用不同代号各自投票。第三个页面只负责汇总。刷新或替换材料会清空当前会话。','Each reviewer opens the same tasks in a separate session with a different alias. Use a third page for reconciliation. Reloading or replacing inputs clears this session.')+'</p>'+
   '<div class="toolbar"><button id="reviewDemo" class="go">'+L('体验两题虚构示例','Try two fictional cases')+'</button>'+
   '<button id="realTemplate">'+L('下载空白格式','Blank input template')+'</button><button id="forgetReal">'+L('清空本页审阅','Clear review')+'</button></div>'+
   '<details id="reviewTerms"><summary>'+L('真实轨迹格式及许可','Real trace format and permissions')+'</summary><p>'+
   L('每批不超过 500 个任务、2 MiB。作者代号必填。请保留版本，移除身份线索，不在证据和候选中加入模型裁决。旧审核记录仅绑定摘要，不计票。','Up to 500 tasks and 2 MiB. Include the author alias and version. Remove identity clues and model verdicts. Prior reviews are bound to the digest and never counted.')+'</p>'+
   '<pre>permission = local-only | redistribution\npurpose = feedback | evaluation\nreviews = []</pre></details>'+
   '<div class="ballot-action"><label><input type="checkbox" id="rights"> '+L('已获本机审阅许可','Authorized for local review')+'</label>'+
   '<button id="realImport" disabled>'+L('导入真实轨迹','Import real traces')+'</button><input id="realFile" hidden type="file" accept=".json"></div>'+
   '<p id="realError" class="bad" role="alert">'+(notice?L(...alerts[notice]):!ready?L('等待本机版本信息与 Web Crypto…','Waiting for the local version and Web Crypto…'):'')+'</p>'+
   (rows.length?'<small id="batchDigest">SDK '+esc(session)+' · '+L('任务集摘要','Batch SHA-256')+' '+batch+'</small>'+
    '<div class="study-tools ballot-modes"><button id="reviewMode" aria-pressed="'+(phase==='review')+'">'+L('个人审阅','Review')+'</button>'+
    '<button id="mergeMode" aria-pressed="'+(phase==='merge')+'">'+L('汇总两票','Reconcile')+'</button></div>'+
    (phase==='review'?reviewView():mergeView()):'')+'</article>';
  if(busy){host.querySelectorAll('button,input,select').forEach(x=>x.disabled=true);return}
  $('reviewDemo').disabled=!ready;
  const replaceOK=()=>!(reviewer||ballots.length)||confirm(L('将清空本页个人选择和已导入票据，继续吗？','Clear this page’s votes and imported ballots?'));
  $('reviewDemo').onclick=()=>{if(replaceOK())load(null,true)};
  $('forgetReal').onclick=()=>{clear();redraw()};
  $('rights').onchange=()=>$('realImport').disabled=!$('rights').checked||!ready;
  $('realImport').onclick=()=>$('realFile').click();
  $('realFile').onchange=e=>{
   if(!$('rights').checked||!ready||!replaceOK())return;
   load(e.target.files[0],false);
  };
  $('realTemplate').onclick=()=>download('local-review-template.json',{kind:'real-traces',rows:[
   {task:'',family:'',author:'',purpose:'feedback',permission:'local-only',version:'',code:'',evidence:'',a:'',b:'',reviews:[]}
  ]});
  if(!rows.length)return;
  $('reviewMode').disabled=merged;
  $('reviewMode').onclick=()=>{if(merged)return;phase='review';notice='';redraw()};
  $('mergeMode').onclick=()=>{
   if(reviewer){notice='role';redraw();return}
   phase='merge';notice='';redraw();
  };
  if(phase==='merge'){
   $('importVotes').onclick=()=>$('voteFiles').click();
   $('voteFiles').onchange=e=>importVotes([...e.target.files]);
   $('resetVotes').onclick=()=>{ballots=[];notice='';redraw()};
   return;
  }
  $('realChoose').onchange=e=>{current=Number(e.target.value);notice='';redraw()};
  if($('swapAB'))$('swapAB').onclick=()=>{
   if(picks[current])return;
   const alias=$('judgeId').value;
   assignment[current]=assignment[current]==='AB'?'BA':'AB';redraw();$('judgeId').value=alias;
  };
  if($('judge'))$('judge').onclick=()=>{
   const id=$('judgeId').value.trim(),choice=$('choice').value;
   if(!identityOK(id)||(reviewer&&id!==reviewer)){$('reviewWarn').textContent=L(...alerts.alias);return}
   if(!outcomes.includes(choice)){$('reviewWarn').textContent=L('请先选择。','Select a choice first.');return}
   if(!allowed[current]||picks[current])return;
   reviewer=id;notice='';picks[current]={digest:fingerprints[current],order:assignment[current],choice};
   const next=passing().find(i=>!picks[i]);if(next!==undefined)current=next;
   redraw();
  };
  const complete=()=>!!reviewer&&passing().length>0&&passing().every(i=>picks[i]);
  $('voteRights').onchange=()=>$('exportVotes').disabled=!$('voteRights').checked||!complete();
  $('exportVotes').onclick=async()=>{
   if(!complete()||!$('voteRights').checked||phase!=='review'||busy)return;
   const token=++epoch;busy=true;redraw();
   try{
    const receipt=seal?.receipt||await sign();
    if(token!==epoch)return;
    await verify(receipt);if(token!==epoch)return;
    const hash=await fingerprint(receipt);if(token!==epoch)return;
    seal={receipt,fingerprint:hash};
    download('review-ballot.json',receipt);notice='';
   }catch{if(token===epoch)notice='seal'}
   finally{if(token===epoch){busy=false;redraw()}}
  };
 }
 return {render,summary,clear,refreshScope};
};
