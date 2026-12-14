'use strict';
// Project Word files are kept in IndexedDB. Only edited body text is carried forward.
// Never carry the approval footer, reviewer identity or previous verification into a new check.
const deskBuild='0.12.0';
async function encodeWord(file){
 const bytes=new Uint8Array(await file.arrayBuffer());
 let s='';
 for(let n=0;n<bytes.length;n+=16384)s+=String.fromCharCode(...bytes.subarray(n,n+16384));
 return btoa(s)
}
async function wordPlan(x,carry=false){
 if(!x.docx)return {mode:'plain'};
 const result=await api({action:'word_base',text:x.text,revised:x.r.revised,docx:await encodeWord(x.docx),carry});
 if(!result.verified)throw Error(T('修订正文读回失败，请重新导入 Word。','Word text did not match. Reimport the document.'));
 if(result.docx){
  result.file=new File([Uint8Array.from(atob(result.docx),ch=>ch.charCodeAt(0))],x.docx.name,{type:x.docx.type});
  delete result.docx
 }
 return result
}
const layoutText=mode=>mode==='preserved'?T('Word 正文读回一致，沿用原文结构。图片、页眉和分页请在 Word 中复查。','Body text verified. Original Word structure retained. Check figures, headers and pagination in Word.'):
 mode==='rebuilt'?T('无法沿用原排版。按纯文本重建会丢失字体、图片或表格，请先检查。','Rebuilding from text may discard fonts, images and tables. Review before proceeding.'):
 T('当前以纯文本为底稿，导出 Word 时按换行分段。','The current base is plain text. New lines become Word paragraphs.');
function deliveryDialog(title,body){
 const modal=$('modal');
 modal.innerHTML=`<div class="delivery"><div class="spread"><h2>${H(title)}</h2>${B('cancel',T('关闭','Close'),'quiet')}</div>${body}</div>`;
 if(!modal.open)modal.showModal();
 modal.scrollTop=0
}
function changeSummary(x){
 const notes=x.impact?.notes||[];
 return `<p>${H(T('旧项目仍可查看。新版本按当前原表重算，旧的人工结论不会自动沿用。','The previous project stays available. Decisions are recomputed and earlier approvals do not carry over.'))}</p>
 ${notes.length?`<h3>${T('需要重新确认的意见','Review previous notes')} · ${notes.length}</h3>${notes.map(n=>`<p class="note"><b>${H(n.who)}</b>　${H(n.text)}<br>${H(n.note)}</p>`).join('')}`:''}
 ${x.firstWord?B('deliveryOriginal:'+x.id,T('下载首次上传的 Word','Download initial Word')):''}`
}
function changeDetails(x){
 const impact=x.impact;
 if(!impact)return '';
 const mark=`<div class="digest">${H(impact.before.slice(0,12))} → ${H(impact.after.slice(0,12))}</div>`;
 return `${mark}${versionTable(currentImpact(x),impact.paired)}${changeSummary(x)}`
}
function previousNotes(x){
 return [...(x.proofs||[]).filter(Boolean),...(x.comments||[]),...x.r.entries.filter(e=>e.reviewer&&e.note).map(e=>({...e,who:e.reviewer}))]
 .map(n=>({who:n.who,note:n.note,text:n.text||n.original}))
}
function draftButton(r){
 return r.complete===true&&!r.numbersOnly?T('下载报告 ↓','Download ↓'):T('导出待复核稿 ↓','Export for review ↓')
}
function adviceLabel(e){
 if(!e?.suggestion||e.changed)return '';
 return e.suggested_ref&&e.status==='CITATION_KEY_MISMATCH'?T(`改引 ${e.suggested_ref} 并下一项`,`Use ${e.suggested_ref} & next`):T('接受并下一项','Apply & next')
}
function tourHint(){
 const label=adviceLabel(current());
 return label?T(`点击「${label}」，然后核对下一项。`,`Select “${label}” to continue.`):T('选中列表里待修正的项目。','Select an open issue to review.')
}
function sentenceMark(escaped){
 return escaped.replace(/并没有|并未|尚未|未曾|没有|并非|预计|假设|可能|未|下降|降低|增长|持平|相较上一年度|较上年|比去年同期|与去年相比/g,'<mark>$&</mark>')
}
function previewBody(x,mode){
 const r=x.r, edits=r.entries.filter(e=>e.changed), open=r.entries.filter(bad);
 const item=e=>`<li>${state(e.status)} ${H(e.revised)}<small>${H(e.reason)}</small></li>`;
 const empty=`<small>${T('无','None')}</small>`;
 return `<p>${H(x.name)} · ${H(x.files[x.primary].name)} <span class="digest">${H(x.files[x.primary].sha.slice(0,12))}</span></p>
 ${scopeWarning(r)}
 ${info(layoutText(mode),mode==='preserved'?'good':'warn')}
 ${x.firstWord?B('deliveryOriginal:'+x.id,T('下载首次上传的 Word','Download initial Word')):''}
 <div class="preview-grid"><section><h3>${T('本次修订','Edits')} · ${edits.length}</h3>
 ${edits.map(e=>`<p>${diffText(e.original,e.revised)}</p>`).join('')||empty}
 ${x.impact?`<details><summary>${T('本期变化','Changes')} · ${x.impact.rows.length}</summary>${changeDetails(x)}</details>`:''}</section>
 <section><h3>${T('待处理','Open')} · ${pending(x)}</h3><ul>${open.map(item).join('')}
 ${r.unparsed.map((u,i)=>`<li>${state('NONE')} ${H(u.text)}<small>${H(gapReason(u))}</small>${x.proofs?.[i]?`<small>${H(x.proofs[i].who)} · ${H(x.proofs[i].note)}</small>`:''}</li>`).join('')}
 ${(r.insights?.conflicts||[]).map(a=>`<li>${H(a.reason||T('文档内部冲突','Internal conflict'))}</li>`).join('')}</ul>${pending(x)?'':empty}
 ${r.human?`<h3>${T('人工确认','Manual review')} · ${r.human}</h3><ul>${r.entries.filter(e=>e.status==='MANUAL').map(item).join('')}</ul>`:''}</section></div>
 ${r.numbersOnly?info(T('仅核对数值，未要求补齐引用。','Reference completeness was not required.'),'warn'):''}
 <div class="row">${B('deliveryOpen:'+x.id,T('返回逐句核验','Review claims'))}
 ${B('deliveryExport:'+x.id,draftButton(r),'primary')}</div>`
}
let pendingBase=null;
function askBase(x,source){
 pendingBase={x,source};
 deliveryDialog(T('选择下一期底稿','Choose the next base'),`${info(layoutText('rebuilt'),'warn')}
 <p>${T('可重新上传与修订正文相同的 Word 来保留其格式，或明确选择纯文本。原项目保留。','Upload a Word document matching the revised body, or choose plain text. The previous project stays available.')}</p>
 <div class="row">${B('deliveryReupload',T('重新上传 Word','Upload Word'),'primary') }${B('deliveryPlain',T('按纯文本继续','Continue as text'))}${B('cancel',T('取消更新','Cancel'))}</div>`)
}
async function wordForNext(x,source){
 if(!x.docx)return {file:null,mode:'plain'};

 const status=await wordPlan(x,true);
 if(status.mode!=='preserved'||!status.file){askBase(x,source);return null}
 return status
}
$('rebaseWord').addEventListener('change',()=>run(()=>locked(async()=>{
 const input=$('rebaseWord'), file=input.files[0];input.value='';
 if(!pendingBase||!file)return;
 const {source,x}=pendingBase;
 let message;
 try{
  const doc=await api('document',file);
  if(doc.text!==x.r.revised)message=T('新 Word 与上期修订正文不一致，请核对后重新选择。','The new Word text differs from the last revision.')
 }catch(error){message=error.message}
 if(message){
  const error=$('modal').querySelector('.notice');error.setAttribute('role','alert');error.textContent=message;return
 }
 $('modal').close();pendingBase=null;
 await applySource(x,source,{file,mode:'preserved'})
})));
async function resumeProject(x){
 reset();p=copy(x);
 if(p.r&&(p.r.engine!==deskBuild||!p.r.inventory)){
  const previous=p.r;
  try{
   const result=await api(payload());
   p.r=result;
   if(result.revised!==previous.revised)p.proofs=[];
   p.versions.unshift(versionRecord(result));p.versions=p.versions.slice(0,30);
   await persist()
  }catch(err){reset();throw err}
 }
 if(p.r)focus=firstOpen(p.r);
 go('check')
}
async function deliveryAction(a,b){
 const x=b?all.find(v=>v.id===b):p;
 if(a==='deliveryOriginal'&&x?.firstWord)return dl(x.firstWord,x.firstWord.name||'Original.docx');
 if(a==='deliveryReupload')return $('rebaseWord').click();
 if(a==='deliveryPlain'&&pendingBase){
  const {source,x}=pendingBase;pendingBase=null;$('modal').close();
  return applySource(x,source,{file:null,mode:'plain'})
 }
 if(!x?.r)return;
 if(a==='deliveryOpen'){$('modal').close();return resumeProject(x)}
 if(a==='deliveryChanges')return deliveryDialog(T('本期变化','Changes this period'),changeDetails(x));
 if(a==='deliveryExport'){
  $('modal').close();
  if(x.id!==p.id||page!=='check')return resumeProject(x).then(()=>bundle(true,'zip'));
  return bundle(true)
 }
 if(a==='deliveryPreview'){
  if(x.r.engine!==deskBuild||!x.r.inventory){await resumeProject(x);return toast(T('已使用新版重新核验，请查看后再预览。','Rechecked with this release. Review before previewing.'))}
  const status=await wordPlan(x);
  return deliveryDialog(T('交付预览','Delivery preview'),previewBody(x,status.mode))
 }
}
function centerActive(){
 const active=document.querySelector('.report [data-point].on'),box=active?.closest('.reading');
 if(!box)return;
 if(innerWidth>860){
  const delta=active.getBoundingClientRect().top-box.getBoundingClientRect().top;
  if(delta<0||delta>box.clientHeight/2)box.scrollTop+=delta-80
 }else if(box.offsetHeight>innerHeight*.7){
  active.scrollIntoView({block:'center'})
 }
}
