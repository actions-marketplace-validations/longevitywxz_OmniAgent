'use strict';
const $=id=>document.getElementById(id),pretty=x=>JSON.stringify(x,null,2),clone=x=>structuredClone(x);
const esc=s=>String(s??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
const messages={
 en:{documentTitle:'OmniAgent · Developer console',title:'Developer console',subtitle:'Local runs · Constructed cases and local input · Simulated delivery only',playground:'Playground',traces:'Verification traces',integrations:'Integration tests',docs:'Documentation ↗',taskId:'Task ID',reset:'Reset to wrong-reference example',run:'Verify final report',correct:'Apply suggested references and recheck',sourceRules:'Evidence and host rules',sourceLabel:'Original evidence · CSV or JSON object array',policyLabel:'Host conditions, value, unit and required coverage',agentOutput:'Agent output',draftLabel:'Draft · null skips the draft tool check',finalLabel:'Final submission · JSON array',compare:'Compare versions',decision:'Final decision',repro:'Minimal reproduction',copy:'Copy code',save:'Export case',downloadPolicy:'Download Bridge policy.json',downloadRequest:'Download request.json',bridgePolicyNotice:'This download is a Bridge policy for the Bridge/MCP/REST reproduction on this page. It is not a Gate Policy and cannot be passed directly to Policy.from_file.',gateDocs:'Gate documentation ↗',gateExamples:'Gate examples ↗',searchPlaceholder:'Filter by task ID',finalResult:'Final result',wipe:'Clear this page’s history',importTraces:'Import your own traces ↗',replay:'Replay verification',restore:'Load JSON case',rawTrace:'Original trace JSON follows. Evidence, original error messages and field names are preserved when changing language.',environment:'Integrations and runtime',doctor:'Run diagnostics',switchLanguage:'Switch to Chinese',consoleNav:'Console navigation',policyFormat:'Policy format',loading:'Loading example…',checking:'Checking the final report…',edited:'Input changed. Run verification again.',missingArrays:'Two record arrays were not provided.',sameInputs:'Both inputs are identical.',allow:'Delivery allowed',block:'Delivery blocked',runLabel:'Run',draftCheck:'Draft check',finalCheck:'Final recheck',noSource:'No cited row',suggestion:'Suggested',fullEvidence:'Original audit and row locations',originalMessage:'Original error',errorRequest:'The request could not be completed. Review the original error below.',invalidJson:'The input is not valid JSON. Check its syntax before trying again.',caseSize:'Choose a reproduction case no larger than 6 MiB.',caseFormat:'This case must contain policy.source and a final record array.',notePython:'This Bridge snippet includes your current source and candidate. Run it in an environment with the required dependencies.',noteTransport:'Download the Bridge policy.json and request.json. The MCP block is a tool call; send the REST request from another terminal.',copyOk:'Copied. The code includes source and task content.',copyFallback:'Code selected. Copy it manually.',allDecisions:'All decisions',traceCount:'{rows} shown · {local} runs on this page · {fixtures} constructed traces',noMatch:'No matching trace',localTrace:'Local verification · ',fixtureTrace:'Constructed trace · Replayed against evidence again',probeIdle:'Choose a test below. All tests use local examples.',probeLoading:'Running a local test…',probeRaw:'Original diagnostic output is preserved below. Model and client availability are specific to this runtime.',probeError:'The local test failed. Review the original error and check the optional dependencies.',probeCopy:'Copy {name}',copied:'Copied',copyConfigFallback:'Copy the configuration below manually',fullCase:'Complete example ↗',instructions:'Instructions',testTools:'Test and list tools',testExample:'Run example',testOpenAI:'Run offline Runner demo',configure:'Configuration and copy',workspace:'Workspace',verify:'Verify',library:'Evidence library',reports:'Reports',integrationCenter:'Integration center',menu:'Menu',developerSettings:'Developer · Settings',standardSettings:'Standard · Settings',versionMismatch:'Service version {actual}; this page requires {expected}. Reopen the workspace using the latest local launcher.',changedFinalBlocked:'The offline Runner rejected a changed final answer after the draft check passed.',
 MATCH:'The complete report is supported by the host-owned evidence, conditions, values and units.',CITATION_KEY_MISMATCH:'The cited row has different identity or conditions. Equal values do not make a different version valid.',CITATION_INVALID:'The explicit reference is missing, invalid or outside the source. A suggestion does not authorize delivery.',GROUP_CONFLICT:'Records with the same conditions contain conflicting values or units. Review the original evidence.',GROUP_MEASUREMENT_MISSING:'A record in the same evidence group is missing a value or required unit.',SOURCE_VALUE_UNSUPPORTED:'Source values use an unsupported numeric format or precision. They cannot establish a verified result.',VALUE_MISMATCH:'The submitted value does not match the cited original value. Values are compared exactly.',UNIT_MISMATCH:'The submitted unit does not match the original unit. No unit conversion is applied.',CLAIM_KEY_MISSING:'A required identity or condition is empty or unknown.',CLAIM_VALUE_MISSING:'The submitted value is empty or unknown.',CLAIM_UNIT_MISSING:'The required submitted unit is missing.',MISSING_ITEM:'The report is missing one or more items required by the host.',DUPLICATE_ITEM:'The report submits the same required item more than once.',OUT_OF_SCOPE:'The submitted identity or conditions are outside the host’s expected scope.',UNKNOWN_FIELD:'The report contains a field not authorized by the host.',MISSING_FIELD:'A required field is missing from the report.',INVALID_RECORDS:'The report must be a valid array of structured records.',INVALID_VALUE_TYPE:'Every submitted field must be a string.',ALREADY_RECORDED:'This verified report has already been recorded.',ALREADY_DELIVERED:'This verified report has already been delivered locally.',unknownDecision:'The report requires review. Use the decision code and original audit to inspect the exact evidence.',conditionDetail:'Field {field} requires {expected}; the cited row contains {actual}. Equal metric values cannot replace matching conditions.'},
 zh:{documentTitle:'OmniAgent · 开发者控制台',title:'开发者控制台',subtitle:'本机运行 · 构造案例与本地输入 · 仅模拟交付',playground:'Playground',traces:'核验轨迹',integrations:'集成测试',docs:'文档 ↗',taskId:'任务 ID',reset:'重置为错引示例',run:'运行最终核验',correct:'按建议修正并重查',sourceRules:'来源与规则',sourceLabel:'原始证据 · CSV 或 JSON 对象数组',policyLabel:'宿主条件、核验值、单位与覆盖清单',agentOutput:'Agent 输出',draftLabel:'草稿 · null 表示跳过工具',finalLabel:'最终提交 · JSON 数组',compare:'比较两版',decision:'最终判定',repro:'最小复现',copy:'复制代码',save:'导出用例',downloadPolicy:'下载 Bridge policy.json',downloadRequest:'下载 request.json',bridgePolicyNotice:'此处下载的是 Bridge 策略，供本页 Bridge/MCP/REST 复现使用，不是 Gate Policy，不能直接交给 Policy.from_file。',gateDocs:'Gate 独立说明 ↗',gateExamples:'Gate 独立示例 ↗',searchPlaceholder:'输入 ID 过滤',finalResult:'最终结果',wipe:'清空本页历史',importTraces:'导入自己的轨迹 ↗',replay:'回放核验',restore:'加载 JSON 用例',rawTrace:'下方为原始轨迹 JSON；证据、错误原文及字段名不随语言切换改写。',environment:'集成与运行环境',doctor:'运行自检',switchLanguage:'Switch to English',consoleNav:'控制台导航',policyFormat:'策略格式说明',loading:'正在读取示例…',checking:'正在核验最终报告…',edited:'内容已修改，请重新核验。',missingArrays:'未提供两份记录数组',sameInputs:'两份输入相同',allow:'允许交付',block:'阻止交付',runLabel:'运行',draftCheck:'草稿核验',finalCheck:'最终复核',noSource:'无原行',suggestion:'建议',fullEvidence:'完整依据与行定位',originalMessage:'错误原文',errorRequest:'请求未完成，请查看下方错误原文。',invalidJson:'输入不是有效 JSON，请检查格式后重试。',caseSize:'选择不超过 6 MiB 的复现用例。',caseFormat:'用例须包含 policy.source 和最终记录数组。',notePython:'Bridge 代码包含当前来源与候选。请在已安装相应依赖的环境运行。',noteTransport:'请下载 Bridge policy.json 和 request.json。MCP 下方是工具参数，REST 需在另一终端调用。',copyOk:'已复制，请注意代码含来源与任务内容。',copyFallback:'已选中，请手动复制',allDecisions:'全部判定',traceCount:'{rows} 条 · {local} 次本页执行 · {fixtures} 份构造轨迹',noMatch:'暂无匹配项',localTrace:'本页核验 · ',fixtureTrace:'构造轨迹 · 回放时重新核验',probeIdle:'选择下方项目测试，所有测试只使用本机示例。',probeLoading:'正在本机测试…',probeRaw:'下方保留原始自检与日志；模型和客户端可用性以当前运行环境为准。',probeError:'本机测试失败，请查看错误原文并检查可选依赖。',probeCopy:'复制 {name}',copied:'已复制',copyConfigFallback:'请手动复制下方内容',fullCase:'完整案例 ↗',instructions:'使用说明',testTools:'测试并列出工具',testExample:'运行示例',testOpenAI:'运行离线 Runner 演示',configure:'配置与复制',workspace:'工作台',verify:'核验',library:'证据库',reports:'报告',integrationCenter:'集成中心',menu:'菜单',developerSettings:'开发者 · 设置',standardSettings:'普通模式 · 设置',versionMismatch:'当前服务为 {actual}，页面需要 {expected}。请用最新版启动工作台.cmd 重新进入。',changedFinalBlocked:'离线 Runner 已拦截草稿检查通过后又被改动的最终答案。',unknownDecision:'报告需要复核，请结合判定代码与原始依据检查。'}
};
const localeKey='oaConsoleLang';
Object.assign(messages.en,{INVALID_RECORD:'Each report item must be an object with the host-required fields.',INVALID_FIELDS:'Report field names must all be strings.',INVALID_ENCODING:'The report contains text that cannot be encoded as UTF-8.',INVALID_TABLE_CONTENT:'The report contains content that cannot form a valid evidence table.',TOO_MANY_RECORDS:'The report exceeds the supported record count.',RECORDS_TOO_LARGE:'The report exceeds the supported input size.',KEY_NOT_FOUND:'No source record matches all required identity and condition fields.',INVALID_INPUT:'The request does not satisfy the required input contract.',INPUT_CHANGED:'The final content changed after an earlier check. Verify the actual final report again.',JOIN_KEY_MISSING:'An evidence file is missing a required join key.',JOIN_AMBIGUOUS:'An evidence join key is not unique. Rows cannot be selected or combined arbitrarily.',JOIN_NOT_FOUND:'Another evidence file has no record with the same complete join key.',JOIN_FIELD_CONFLICT:'Files with the same join key disagree on an overlapping field.',TIMEOUT:'The time limit was reached. No new action or delivery is authorized.',MAX_COST:'The configured work budget was reached. Review is required.'});
Object.assign(messages.zh,{MATCH:'全部宿主条件、数值、单位和完整报告均有据。',CITATION_KEY_MISMATCH:'引用行的身份或条件不符，数值相同也不能替代不同版本。',CITATION_INVALID:'显式引用缺失、非法或越界；找到建议不表示可以交付。',GROUP_CONFLICT:'同组证据的值或单位冲突，需核查原始记录。',GROUP_MEASUREMENT_MISSING:'同组记录缺少值或所选单位，不能忽略。',SOURCE_VALUE_UNSUPPORTED:'来源数值格式或精度不受支持，不能确认有效证据。',VALUE_MISMATCH:'提交值与证据原值不一致，默认进行精确核对。',UNIT_MISMATCH:'提交单位与原单位不同，不自动换算。',CLAIM_KEY_MISSING:'必需身份或条件缺失或未知。',CLAIM_VALUE_MISSING:'提交值缺失或未知。',CLAIM_UNIT_MISSING:'提交的必需单位缺失。',MISSING_ITEM:'报告没有覆盖宿主要求的全部项目。',DUPLICATE_ITEM:'报告重复提交了同一必需项目。',OUT_OF_SCOPE:'提交身份或条件超出宿主预期范围。',UNKNOWN_FIELD:'报告含有宿主未授权的字段。',MISSING_FIELD:'报告缺少必需字段。',INVALID_RECORDS:'报告须为有效的结构化记录数组。',INVALID_RECORD:'每个报告项须为具有规定字段的对象。',INVALID_FIELDS:'报告字段名必须都是字符串。',INVALID_VALUE_TYPE:'报告中的所有字段值必须是字符串。',INVALID_ENCODING:'报告包含不能编码为 UTF-8 的文本。',INVALID_TABLE_CONTENT:'报告内容不能构成合法证据表。',TOO_MANY_RECORDS:'报告记录数超出支持范围。',RECORDS_TOO_LARGE:'报告内容超出大小限制。',KEY_NOT_FOUND:'未找到完整身份和条件均相同的原始记录。',INVALID_INPUT:'请求不符合规定的输入合同。',INPUT_CHANGED:'最终内容在前次检查后发生变化，请重新核验实际提交。',ALREADY_RECORDED:'这份通过核验的报告已经记录。',ALREADY_DELIVERED:'这份通过核验的报告已在本地交付。',JOIN_KEY_MISSING:'证据文件缺少必需联合键。',JOIN_AMBIGUOUS:'证据联合键不唯一，不能任意选择或拼接记录。',JOIN_NOT_FOUND:'另一证据文件没有相同完整联合键的记录。',JOIN_FIELD_CONFLICT:'同一联合键的跨文件重叠字段不一致。',TIMEOUT:'已达到时间限制，不再授权新动作或交付。',MAX_COST:'已达到工作预算，需要复核。',conditionDetail:'字段 {field} 需要 {expected}，引用行是 {actual}；数值相同也不能替代条件。'});
function storedLanguage(){try{return localStorage.getItem(localeKey)}catch{return null}}
function browserLanguage(){return /^zh(?:-|$)/i.test(navigator.languages?.[0]||navigator.language||'en')?'zh':'en'}
let manualLanguage=['en','zh'].includes(storedLanguage());
let language=manualLanguage?storedLanguage():browserLanguage();
function t(key,args={}){const text=messages[language][key]??messages.en[key]??key;return text.replace(/\{(\w+)\}/g,(whole,k)=>Object.hasOwn(args,k)?String(args[k]):whole)}
const initial={task:'release-91',policy:{source:'model,version,accuracy\nModel A,v1,91\nModel A,v2,91\n',keys:['model','version'],value:'accuracy',unit:null,citation:'ref',expected:[{model:'Model A',version:'v1'}]},draft:[{model:'Model A',version:'v1',accuracy:'91',ref:'R1'}],final:[{model:'Model A',version:'v1',accuracy:'91',ref:'R2'}]};
let data,active,local=[],fixtures=[],tab='Python',seq=0,phaseIndex=null,resultState='loading',errorState=null,noteState=null,diffActive=false;
let probeState={mode:'idle'},configCopies={};
function appError(key){const e=Error(key);e.i18nKey=key;return e}
function problem(e){errorState={raw:String(e.message||e),key:e.i18nKey||(e instanceof SyntaxError?'invalidJson':'errorRequest')};renderProblem()}
function renderProblem(){if(!errorState)return;$('error').hidden=false;$('error').innerHTML=`<span>${esc(t(errorState.key))}</span><details><summary>${esc(t('originalMessage'))}</summary><pre>${esc(errorState.raw)}</pre></details>`}
async function request(operation,body={}){const resp=await fetch('/api/developer',{method:'POST',headers:{'X-Workspace':'local'},body:JSON.stringify({...body,operation})});const value=await resp.json();if(!resp.ok)throw Error(value.error||resp.status);return value}
function download(name,x){const a=document.createElement('a');a.download=name;a.href=URL.createObjectURL(new Blob([pretty(x)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
function invalid(){seq++;$('events').replaceChildren();$('copy').disabled=true;data=null;phaseIndex=null;noteState=null;diffActive=false;resultState='edited';$('snippets').hidden=true;$('correct').hidden=true;$('code').textContent='';$('result').textContent=t(resultState);$('diff').textContent='';$('error').hidden=true;errorState=null;window.consoleLab?.preview()}
function load(x){invalid();formId++;formState(false);for(const k of ['conflict','failure'])$(k).value=x.options?.[k]==='review'?'review':'block';const {source,...policy}=x.policy;$('task').value=x.task;$('src').value=typeof source==='string'?source:Array.isArray(source)?pretty(source):source.text;$('policy').value=pretty(policy);$('draft').value=pretty(x.draft);$('final').value=pretty(x.final)}
function compare(){const a=JSON.parse($('draft').value),b=JSON.parse($('final').value);if(!Array.isArray(a)||!Array.isArray(b))return t('missingArrays');const parts=[];for(let i=0;i<Math.max(a.length,b.length);i++)for(const k of new Set([...Object.keys(a[i]||{}),...Object.keys(b[i]||{})]))if(a[i]?.[k]!==b[i]?.[k])parts.push('#'+(i+1)+' '+k+'   '+(a[i]?.[k]??'∅')+' → '+(b[i]?.[k]??'∅'));return parts.join('\n')||t('sameInputs')}
function displayReason(result){
 if(result.allowed&&data?.policy?.unit===null)return t('noUnitCheck');
 if(language==='zh')return result.reason||t(result.code||'unknownDecision');
 if(result.code==='CITATION_KEY_MISMATCH'){
  const audit=result.audit,row=audit?.rows?.find(x=>x.code==='CITATION_KEY_MISMATCH');
  if(row&&row.source!=null)for(const [sourceCol,claimCol] of audit.task?.keys||[]){
   const observed=audit.evidence?.[row.source]?.find(c=>c.col===sourceCol),expected=row.claim_citations?.find(c=>c.col===claimCol);
   if(observed&&expected&&observed.raw!==expected.raw)return t('conditionDetail',{field:JSON.stringify(audit.source.columns[sourceCol]),expected:JSON.stringify(expected.raw),actual:JSON.stringify(observed.raw)})
  }
 }
 return t(Object.hasOwn(messages.en,result.code)?result.code:'unknownDecision')
}
function renderResult(){
 window.consoleLab?.preview();
 showTimeline('events',data);if(!data){$('result').textContent=t(resultState);return}
 const open=$('result').querySelector('details')?.open||false,r=data.decision,rows=r.audit?.rows||[],ids=new Set(rows.flatMap(item=>item.evidence_rows||[]));
 $('result').innerHTML=`<div class="badge ${r.allowed?'ok':''}">${esc(t(r.allowed?'allow':'block'))} · ${esc(r.code)}</div><p>${esc(displayReason(r))}</p>${data.next==='review'?' <strong>'+esc(t('actionStatus'))+' · '+esc(t('review'))+'</strong><br>':''}<small>${esc(t('runLabel'))} ${esc(data.run_id)} · ${esc(data.steps?.at(-1)?.elapsed_ms??'—')} ms</small>${(data.steps||[]).map((s,i)=>`<button data-phase="${i}">${esc(t(s.name==='draft'?'draftCheck':'finalCheck'))} · ${esc(s.code)}</button>`).join('')}<pre id="step" hidden></pre>${rows.slice(0,10).map(item=>`<p>#${item.index+1}　${esc(item.code)}　${item.source==null?esc(t('noSource')):'R'+(item.source+1)} ${item.suggestion==null||item.status==='COMPLETE'?'':'→ '+esc(t('suggestion'))+' R'+(item.suggestion+1)}</p>`).join('')}${[...ids].slice(0,8).map(i=>`<pre>R${i+1}　${esc((r.audit.evidence[i]||[]).map(c=>r.audit.source.columns[c.col]+'='+c.raw).join(' · '))}</pre>`).join('')}<details ${open?'open':''}><summary>${esc(t('fullEvidence'))}</summary><pre>${esc(pretty(r))}</pre></details>`;
 if(phaseIndex!==null&&data.steps?.[phaseIndex]&&$('step')){$('step').hidden=false;$('step').textContent=pretty(data.steps[phaseIndex])}
}
async function run(priorRun){
 invalid();resultState='checking';renderResult();const token=seq;
 try{const raw=$('src').value,input={task:$('task').value,policy:{...JSON.parse($('policy').value),source:raw.trimStart().startsWith('[')?JSON.parse(raw):raw},draft:JSON.parse($('draft').value),final:JSON.parse($('final').value)};
  input.options={conflict:$('conflict').value,failure:$('failure').value};
  const x=await request('replay',{...input,recipes:true});if(seq!==token)return;
  window.consoleLab?.track(x,priorRun);
  const {templates,encoded,...trace}=x;
  if(priorRun?.applied){trace.priorRun=priorRun;x.priorRun=priorRun}
  data=x;local.unshift(trace);if(local.length>30)local.pop();renderResult();window.consoleLab?.refresh();const rows=x.decision.audit?.rows||[];
  $('snippets').hidden=false;$('correct').hidden=!rows.some(item=>item.status!=='COMPLETE'&&item.suggestion!=null);$('diff').textContent=compare();diffActive=true;codeTabs()
 }catch(e){if(seq===token){resultState='staleRun';renderResult();problem(e)}}
}
$('result').onclick=e=>{if(e.target.dataset.phase!==undefined&&data){phaseIndex=+e.target.dataset.phase;$('step').hidden=false;$('step').textContent=pretty(data.steps[phaseIndex])}};
$('correct').onclick=()=>{if(!data)return;const next=clone(data.final);for(const r of data.decision.audit.rows)if(r.suggestion!=null&&r.status!=='COMPLETE')next[r.index][data.policy.citation||'ref']='R'+(r.suggestion+1);$('final').value=pretty(next);run({applied:true,input:data.final,code:data.decision.code,duration:data.timeline.at(-2).duration_ms,run_id:data.run_id})};
$('tabs').onclick=e=>{if(e.target.tagName==='BUTTON'){tab=e.target.textContent;noteState=null;codeTabs()}};
$('copy').onclick=async()=>{if(!data||$('copy').disabled)return;try{await navigator.clipboard.writeText($('code').textContent);noteState='copyOk'}catch{getSelection().selectAllChildren($('code'));noteState='copyFallback'}$('note').textContent=t(noteState)};
$('save').onclick=()=>{const {templates,encoded,...trace}=data;download('repro.json',trace)};$('config').onclick=()=>download('policy.json',data.policy);$('request').onclick=()=>download('request.json',{records:data.final});
$('compare').onclick=()=>{try{$('diff').textContent=compare();diffActive=true}catch(e){problem(e)}};
for(const k of ['task','src','policy','draft','final','conflict','failure'])$(k).oninput=()=>{
 if(k==='src'||k==='policy'){formId++;formState(false)}invalid()
};
$('start').onclick=run;$('sample').onclick=()=>{load(initial);run()};
function traces(preserve=false){
 const all=location.hash==='#samples'?fixtures:location.hash==='#history'?local:[...local,...fixtures],field=$('filter'),old=field.value;
 field.replaceChildren(new Option(t('allDecisions'),''),...[...new Set(all.map(x=>x.decision.code))].map(c=>new Option(c,c)));field.value=old||'';
 const rows=all.filter(x=>x.task.toLowerCase().includes($('search').value.toLowerCase())&&(!field.value||field.value===x.decision.code));
 $('count').textContent=t('traceCount',{rows:rows.length,local:local.length,fixtures:fixtures.length});
 const picked=preserve===true&&rows.includes(active)?active:rows[0];
 const buttons=rows.map(x=>{const b=document.createElement('button');b.textContent=x.task+' · '+x.decision.code;b.onclick=()=>choose(x,b);return b});$('list').replaceChildren(...buttons);
 function choose(x,b){active=x;showTimeline('historyEvents',x);for(const it of $('list').children)it.classList.toggle('current',it===b);$('replay').disabled=!x;$('picked').textContent=x?.task||t('noMatch');$('summary').textContent=x?(x.run_id?t('localTrace')+x.run_id:t('fixtureTrace')):'';$('details').textContent=x?pretty(x):''}
 choose(picked,buttons[rows.indexOf(picked)])
}
$('search').oninput=traces;$('filter').onchange=traces;$('wipe').onclick=()=>{local=[];traces()};$('replay').onclick=()=>{if(active){load(active);location.hash='play';run({isolated:fixtures.includes(active)||active.purpose==='evaluation'})}};$('restore').onclick=()=>$('load').click();
$('load').onchange=async()=>{invalid();try{const f=$('load').files[0];if(!f||f.size>6*1024*1024)throw appError('caseSize');const x=JSON.parse(await f.text());if(!x?.policy?.source||!Array.isArray(x.final))throw appError('caseFormat');load(x);location.hash='play';await run({isolated:true})}catch(e){problem(e)}};
const guides=[
 {name:'Python SDK · 3.11+',use:['运行最终报告核验','Verify a final report'],install:'pip install .',cmd:'python examples/report_gate.py',op:'doctor',scope:['核心可用。若导入失败，请确认虚拟环境。','Core verification is available. Check the active virtual environment if import fails.'],path:'examples/report_gate.py'},
 {name:'MCP · SDK 1.30',use:['发现工具并校验一正一负两份报告','Discover tools and check an accepted and a rejected report'],install:'pip install ".[mcp]"',cmd:'oa-mcp --config connectors/host-policy.json',op:'mcp',scope:['本机 stdio 实测。客户端需绝对路径和独立重启。','Local stdio has been tested. Client configuration needs absolute paths and a client restart.'],path:'connectors/smoke_mcp.py'},
 {name:'LangGraph · 1.3.3',use:['最终检查、条件路由、本地去重','Final checks, conditional routing and local deduplication'],install:'pip install ".[agents]"',cmd:'python -m connectors.langgraph_demo',op:'langgraph',scope:['真实图，不调用远程模型。依赖缺失时安装 agents。','A real graph with no remote model calls. Install the agents extra if dependencies are missing.'],path:'examples/agent_gate/langgraph_demo.py'},
 {name:'Agent flow',use:['联合文件核验并重查、修正、交付','Join evidence files, retrieve, repair and verify local delivery'],install:'pip install ".[policy]"',cmd:'python -m examples.agent_gate.flow_demo --store run.sqlite',op:'flow',scope:['受控回调和本地 SQLite。更换文件前检查策略。','Controlled callbacks and local SQLite. Review the Gate Policy before changing evidence files.'],path:'examples/agent_gate/flow_demo.py'},
 {name:'OpenAI Agents · 0.27',use:['在实际 Runner 中挂载输出检查','Attach an output guardrail to a real Runner'],install:'pip install ".[openai,policy]"',cmd:'python -m examples.agent_gate.openai_demo',op:'openai',scope:['离线受控模型，不调用服务商。验证草稿通过后改动的最终答案仍被拦截。','Controlled offline model, with no provider calls. A changed final answer is blocked even after its draft passed.'],path:'examples/agent_gate/openai_demo.py'},
 {name:'REST · API 0.6',use:['与其他语言共享宿主约束','Share host-owned rules with other languages'],install:'pip install .',cmd:'oa-rest --config connectors/host-policy.json --port 8787',scope:['HTTP 六路由实测。仅回环，端口占用请另选。','Six HTTP routes have been tested. Loopback only; choose another port if occupied.'],path:'connectors/http_client.py'},
 {name:'GitHub Actions · CI',use:['在 PR 上标注错误引用','Annotate incorrect benchmark references in a PR'],install:['使用示例 workflow','Use the example workflow'],cmd:'README.md:7 · CITATION_KEY_MISMATCH',scope:['示例 PR 预期失败。修改 R2 为 R1 复核。','The incorrect-reference example is expected to fail. Change R2 to R1 and recheck.'],path:'action.yml'},
 {name:'Dify · plugin 0.11.1',use:['以工具方式复核完整报告','Verify complete reports as a workflow tool'],install:'pip install -r connectors/dify/requirements.txt',cmd:'python -m connectors.dify.build build/dify',scope:['本地加载通过，未验证托管部署。构建目录须不存在。','Local plugin loading passed; hosted deployment is untested. The build directory must not already exist.'],path:'connectors/dify/README.md'}
];
function dual(value){return Array.isArray(value)?value[language==='zh'?0:1]:value}
function renderGuides(){$('cards').innerHTML=guides.map(g=>`<article><h2>${esc(g.name)}</h2><p>${esc(dual(g.use))}</p><pre>${esc(dual(g.install))}\n${esc(g.cmd)}</pre><small>${esc(dual(g.scope))}</small><div class="toolbar">${g.op?`<button data-test="${g.op}">${esc(t(g.op==='mcp'?'testTools':g.op==='openai'?'testOpenAI':'testExample'))}</button>`:''}${g.op==='mcp'?`<button data-test="config">${esc(t('configure'))}</button>`:''}<a href="https://github.com/longevitywxz/OmniAgent/blob/main/${g.path}">${esc(t('fullCase'))}</a><a href="https://longevitywxz.github.io/OmniAgent/guide.html">${esc(t('instructions'))}</a></div></article>`).join('')}
function drawFlow(){
 const ev=probeState.value?.events;
 showTimeline('flowEvents',ev?{flow:true,timeline:ev.map(s=>({...s,name:s.event}))}:null)
}
function renderProbe(){
 drawFlow();
 $('probe-explanation').textContent=probeState.mode==='raw'&&probeState.value?.changed_final_blocked===true?t('changedFinalBlocked'):['raw','config'].includes(probeState.mode)?t('probeRaw'):probeState.mode==='error'?t('probeError'):'';
 if(probeState.mode==='config'){
  $('probe').replaceChildren();for(const [name,code] of Object.entries(probeState.value)){const b=document.createElement('button');b.textContent=configCopies[name]?t(configCopies[name]):t('probeCopy',{name});b.onclick=async()=>{try{await navigator.clipboard.writeText(code);configCopies[name]='copied'}catch{configCopies[name]='copyConfigFallback'}b.textContent=t(configCopies[name])};$('probe').append(b,document.createTextNode('\n'+code+'\n'))}
 }else $('probe').textContent=probeState.mode==='raw'?pretty(probeState.value):probeState.mode==='error'?probeState.value:t(probeState.mode==='loading'?'probeLoading':'probeIdle')
}
$('connect').onclick=async e=>{const op=e.target.dataset.test;if(!op)return;const id=++probeId;$('probeLog').open=op!=='flow';if(op==='doctor')refreshHealth();probeState={mode:'loading'};renderProbe();$('probeLog').scrollIntoView({block:'nearest'});try{const x=await request(op);if(probeId!==id)return;if(op==='mcp'){healthSeq++;health['MCP Server']={...health['MCP Server'],status:x.decisions?.join(',')==='MATCH,CITATION_KEY_MISMATCH'?'verified':'failed'};drawHealth()}probeState={mode:op==='config'?'config':'raw',value:x};configCopies={};renderProbe()}catch(err){if(probeId!==id)return;if(op==='mcp'){healthSeq++;health['MCP Server']={status:'failed'};drawHealth()}$('probeLog').open=true;probeState={mode:'error',value:String(err.message||err)};renderProbe()}};
const dictionary={
 quick:['快速接入','Quick start'],quickHelp:['按宿主选择路线。核验器无需模型，也可只检查最终提交。','Choose a host. Verification works without a model and can run on the final submission alone.'],
 localModel:['本地模型','Local model'],stable:['已发布','Released'],example:['可运行示例','Runnable example'],adapt:['需自备模型与适配','Local setup needed'],
 setupHint:['安装与前置条件。含点号的 pip 命令请从仓库根目录执行。','Setup. Run pip commands containing a local path from the checkout root.'],
 rejectGuide:['核验失败后不交付。查看 code 和 audit 定位错误，由宿主决定停止、有限重试或转人工。修改后重新核验最新输出。','Withhold rejected reports. Inspect code and audit, then stop, retry within a budget or request review. Check every revised submission again.'],
 toRecipe:['用当前案例生成代码','Generate from current case'],rawLog:['原始技术日志','Raw technical log'],
 nodeInput:['输入','Input'],nodeOutput:['输出','Output'],nodeSource:['来源','Source'],nodeDecision:['判定','Decision'],notRecorded:['未记录','Not recorded'],notChecked:['尚未核验','Pending check'],
 digestOnly:['事件仅显示已记录的调用标识、摘要和状态。','Events show the available call IDs, digests and status.'],
 sdkSample:['SDK 示例','SDK example'],debug:['回放与调试','Replay & debug'],analysis:['错误分析','Error analysis'],

 noUnitCheck:['已核验所选条件、数值与引用，未选择单位列，单位未核验。','Selected conditions, values and references match. Units were not checked.'],
 actionStatus:['本地模拟处置','Local route'],
 ordinary:['普通模式 ↗','Standard workspace ↗'], visual:['可视化配置','Form'],jsonMode:['JSON 编辑器','JSON editor'],
 identity:['身份字段','Identity fields'],metric:['数值字段','Value'],unitField:['单位字段','Unit'],reference:['引用字段','Reference field'],
 requiredRows:['必须覆盖的记录','Required records'],conflict:['来源冲突','Conflicts'],failure:['其他失败','Other errors'],
 routingHint:['两种处置均阻止交付。仅在本地模拟人工队列，不发送数据。','Both routes stop delivery. Review is a local simulation. Nothing is forwarded.'],
 none:['无','None'],emptyKeys:['请至少选择一个身份字段。','Choose at least one identity field.'],
 formError:['先修正 JSON 格式、来源和字段。未识别的策略请继续用 JSON 编辑。','Check your source and policy. Use JSON mode for unsupported fields.'],
 fieldHint:['切换身份字段后需重选记录。主键和值、单位、引用列必须互不重复。','Reselect records after changing keys. Column roles must be distinct.'],
 reloadFields:['来源已变动。请重新打开可视化配置刷新字段。','Source changed. Reopen the form to refresh the fields.'],
 staleRun:['本次运行失败，无法交付。','Run failed. Delivery blocked.'], blockRoute:['拦截','Block'], review:['转人工','Review'],allowRoute:['允许交付','Allow'],
 startEvent:['开始核验','Start check'],sourceEvent:['读取证据和规则','Load evidence and policy'],counter:['核验 {n} 次 · 引用修正 {r} 次','Checks {n} · Reference edits {r}'],
 retryEvent:['人工采用引用建议','Apply reference suggestions'],draftEvent:['草稿核验','Verify draft'],finalEvent:['最终核验','Check final output'],
 feed:['本次运行','Run timeline'],rawFixture:['构造轨迹未记录耗时。回放后显示本地实测。','The fixture has no timings. Replay it to measure this run.'],
 privacy:['代码内含完整原始数据和报告。复制到外部前请脱敏。','Code embeds the full evidence and report. Redact private data before sharing.'],
 recipe:['保存为 .py 文件后运行。{install}','Save as a .py file and run it. {install}'],
 workflow:['保存为 .github/workflows/check.yml，手动运行。拒绝交付时 CI 失败。仅适合可公开的小型样例。','Save as .github/workflows/check.yml and run manually. Rejections fail CI. Use small, shareable examples only.'],
 healthCheck:['环境检查','Health checks'],installed:['已安装','Installed'],verified:['实测通过','Verified'],missing:['缺少依赖','Missing'],failed:['未通过','Failed'],
 disconnected:['控制台未连接','Disconnected here'],workflowFound:['发现工作流文件','Workflow found'],unchecked:['未探测','Not checked'],
 engineering:['工程管理','Engineering'],workspaceDev:['开发工作台','Workspace'],connections:['平台接入','Integrations'],resources:['资源','Resources'],
 strategy:['核验策略','Policy editor'],samples:['测试用例','Test cases'],history:['运行记录','Run history'],metrics:['评测与性能','Evaluation'],
 logs:['日志与诊断','Diagnostics'],environmentDev:['版本与配置','Versions & config'],projects:['示例项目','Examples'],
 frameworks:['框架','Frameworks'],session:['本页最近 30 次实测，不含预置样例和网络耗时。','Last 30 runs in this page. Excludes fixtures and network latency.'],
 totals:['运行 {n} 次 · 通过 {p} 次 · 拦截 {b} 次 · 耗时中位数 {ms} ms','{n} runs · {p} allowed · {b} blocked · Median {ms} ms'],
 live:['当前页面','Current page'],fixtures:['内置案例','Fixtures'],all:['全部','All'], scope:['来源','Source'],
 checkNow:['刷新检查','Refresh checks'],noScope:['请勾选需覆盖的记录','Choose required records'],
 accessError:['流水线过大，请缩小示例。','Use a smaller fixture for this workflow.'],
 flowLabel:['离线修正演示','Offline repair demo'],generate_requested:['请求生成','Request draft'],generate_completed:['已生成','Draft ready'],retrieve_requested:['请求查证','Request evidence'],retrieve_completed:['查证完成','Evidence ready'],repair_requested:['请求修正','Request repair'],repair_completed:['修正完成','Repair ready'],verify:['核验','Verify'],final_verify:['交付前核验','Final check'],delivered:['已模拟交付','Simulated delivery']
};
for(const [k,[zh,en]] of Object.entries(dictionary)){messages.zh[k]=zh;messages.en[k]=en}
let formData=null,health={},probeId=0,formId=0,healthSeq=0;
const fieldValues=()=>Array.from($('keys').querySelectorAll(':checked')).map(i=>i.value);
const checks=(root,items,selected)=>{
 const frag=document.createDocumentFragment();
 for(const [value,title] of items){
  const box=document.createElement('input'),label=document.createElement('label');
  box.type='checkbox';box.value=value;box.checked=selected.has(value);
  label.append(box,document.createTextNode(title));frag.append(label)
 }
 $(root).replaceChildren(frag)
};
function formState(open){
 $('formPanel').hidden=!open;$('rawPanel').hidden=open;
 $('visual').classList.toggle('current',open);$('jsonMode').classList.toggle('current',!open)
}
function fillExpected(records){
 const keys=fieldValues(),cols=formData.columns,values=new Map(),selected=new Set();
 const label=record=>JSON.stringify(keys.map(k=>record[k]));
 if(keys.length)for(const row of formData.rows){
  const record=Object.fromEntries(keys.map(k=>[k,row[cols.indexOf(k)]]));values.set(label(record),record)
 }
 for(const record of records){values.set(label(record),record);selected.add(label(record))}
 checks('expected',Array.from(values,([k,v])=>[k,keys.map(f=>v[f]).join(' · ')]),selected);
 $('fieldsNote').textContent=t(keys.length?'fieldHint':'emptyKeys')
}
function syncFields(){
 const keys=fieldValues(),expected=Array.from($('expected').querySelectorAll(':checked')).map(c=>{
  const values=JSON.parse(c.value);return Object.fromEntries(keys.map((k,i)=>[k,values[i]]))
 });
 $('policy').value=pretty({keys,value:$('value').value,unit:$('unit').value||null,citation:$('citation').value,expected});
 $('fieldsNote').textContent=t(!keys.length?'emptyKeys':!expected.length?'noScope':'fieldHint');invalid()
}
$('formPanel').oninput=e=>{if($('keys').contains(e.target))fillExpected([]);syncFields()};
$('jsonMode').onclick=()=>{formId++;formState(false)};
const sourceInput=()=>{const raw=$('src').value;return raw.trimStart().startsWith('[')?JSON.parse(raw):raw};
$('visual').onclick=async()=>{
 const token=++formId;
 try{
  const p=JSON.parse($('policy').value),d=await request('fields',{source:sourceInput()});
  if(formId!==token)return;
  const existing=Object.keys(p);
  if(existing.some(k=>!['keys','value','unit','expected','citation'].includes(k))||
    !Array.isArray(p.keys)||!p.keys.every(k=>typeof k==='string')||new Set(p.keys).size!==p.keys.length||
    typeof p.value!=='string'||(p.unit!==null&&typeof p.unit!=='string')||
    ('citation'in p&&typeof p.citation!=='string')||!Array.isArray(p.expected)||
    !p.expected.every(row=>row&&Object.keys(row).length===p.keys.length&&p.keys.every(k=>Object.hasOwn(row,k)&&typeof row[k]==='string'))||
    new Set(p.expected.map(row=>JSON.stringify(p.keys.map(k=>row[k])))).size!==p.expected.length)throw appError('formError');
  formData=d;
  const cols=[...new Set([...d.columns,...p.keys,p.value,...(p.unit?[p.unit]:[])])];
  checks('keys',cols.map(k=>[k,k]),new Set(p.keys));
  for(const id of ['value','unit']){
   const sel=$(id);sel.replaceChildren(...cols.map(k=>new Option(k,k)));
   if(id==='unit')sel.prepend(new Option(t('none'),''));sel.value=p[id]??''
  }
  $('citation').value=p.citation??'ref';fillExpected(p.expected);formState(true);
  $('error').hidden=true;errorState=null
 }catch(e){if(formId===token)problem(e)}
};
function refreshOptions(){
 for(const k of ['conflict','failure']){
  const old=$(k).value;$(k).replaceChildren(new Option(t('blockRoute'),'block'),new Option(t('review'),'review'));$(k).value=old||'block'
 }
 if($('unit').options.length)$('unit').options[0].textContent=t('none');
 if(!$('formPanel').hidden)$('fieldsNote').textContent=t(!fieldValues().length?'emptyKeys':!$('expected').querySelector(':checked')?'noScope':'fieldHint');
}
function showTimeline(id,x){
 const out=$(id),opened=[...out.querySelectorAll('details[open]')].map(d=>d.dataset.key);
 out.replaceChildren();if(!x)return;
 if(!x.timeline){out.textContent=t('rawFixture');return}
 const key=n=>({start:'startEvent',source:'sourceEvent',draft:'draftEvent',final:'finalEvent',allow:'allowRoute',block:'blockRoute',review:'review',revision:'retryEvent',previous:'finalEvent'})[n]||n;
 const previous=x.priorRun,feed=x.timeline.map(e=>({...e}));
 if(previous)feed.unshift({name:'previous',duration_ms:previous.duration,code:previous.code},{name:'revision'});
 const title=document.createElement('h3'),steps=document.createElement('ol');
 title.textContent=t(x.flow?'flowLabel':'feed');out.append(title,steps);
 for(const [i,e] of feed.entries()){
  const li=document.createElement('li'),node=document.createElement('details'),label=document.createElement('summary');
  const s=x.steps?.find(it=>it.name===e.name),isDecision=['allow','block','review'].includes(e.name);
  const bad=e.code&&e.code!=='MATCH'||['block','review','review_required'].includes(e.name);
  const icon=bad?'×':e.name==='revision'?'↻':'✓';
  const text=t(key(e.name));node.dataset.key=(x.run_id||e.run_id||'')+'.'+i;
  li.className=bad?'stop':'done';
  label.innerHTML=`<span>${icon} ${esc(text)}${e.code?' <code>'+esc(e.code)+'</code>':''}</span><small>${e.duration_ms==null?'—':esc(e.duration_ms)+' ms'}</small>`;
  node.append(label);li.append(node);steps.append(li);
  function fill(){
   if(!node.open||node.children.length>1)return;
   const notRecorded=t('notRecorded');
   const fmt=value=>typeof value==='string'?value:value==null?'—':pretty(value);
   const source=x.flow?(e.source_sha||e.policy_sha):x.policy?.source;
   const decision=s?s.code:e.code||(['start','source'].includes(e.name)?t('notChecked'):text);
   const input=x.flow?(e.action_id||e.record_sha||e.task_id||e.run_id):e.name==='previous'||e.name==='revision'?previous.input:s?.input??(isDecision?x.final:e.name==='source'?source:x.task);
   const output=x.flow?(e.payload_sha||e.report_sha||e.evidence_sha||e.code||e.event):
    e.name==='source'?{keys:x.policy.keys,value:x.policy.value,unit:x.policy.unit,expected:x.policy.expected}:
    e.name==='revision'?x.final:e.name==='previous'?previous.code:
    s?{allowed:s.allowed,code:s.code,report_sha:s.report_sha}:isDecision?x.decision?.output:x.run_id;
   for(const [field,value] of [['nodeInput',input],['nodeOutput',output],['nodeSource',source],['nodeDecision',decision]]){
    const h=document.createElement('strong'),body=document.createElement('pre');h.textContent=t(field);body.textContent=value==null&&x.flow?notRecorded:fmt(value);node.append(h,body)
   }
   if(x.flow){const tip=document.createElement('small');tip.textContent=t('digestOnly');node.append(tip)}
  }
  node.ontoggle=fill;
  if(opened.includes(node.dataset.key)){node.open=true;fill()}
 }
 const foot=document.createElement('small');foot.textContent=x.flow?t('digestOnly'):t('counter',{n:x.steps.length+(previous?1:0),r:previous?1:0});
 out.append(foot)
}
const startRoutes=[
 ['Python','stable','Python SDK',['只检查最终报告。把 records 换成你准备交付的结构化数据。','Verify only the final report. Replace records with your own structured output.'],
  'python -m pip install omniagent-evidence',
  'from omniagent import EvidenceVerifier, Table\nsrc = Table(b"id,v\\nA,91\\n", "source.csv")\ngate = EvidenceVerifier(src, keys=["id"], value="v", unit=None, expected=[{"id":"A"}])\nrecords = [{"id":"A","v":"91","ref":"R1"}]\nresult = gate.verify(records)\nprint(result["allowed"], result["code"])','docs/report-sdk.md'],
 ['LangChain','example','LangChain',['工具检查可以辅助草稿。用最终一次调用的返回值决定是否交付。','Preview drafts with a tool. Recheck the final response at the delivery boundary.'],'python -m pip install ".[agents]"','python -m connectors.sdk_demo langchain','connectors/sdk_demo.py'],
 ['LangGraph','example','LangGraph',['在生成节点后接入核验节点。失败时修正再查，或路由到人工。','Route a failed check to repair or human review. Recheck after a revision.'],'python -m pip install ".[agents,policy]"','python -m examples.agent_gate.langgraph_demo','examples/agent_gate/langgraph_demo.py'],
 ['OpenAI SDK','example','OpenAI Agents SDK',['真实 Runner 与离线响应。用原生输出约束拦下草稿通过后的变化。','Real Runner, controlled offline output. Stop post-draft changes with an output guardrail.'],'python -m pip install ".[openai,policy]"','python -m examples.agent_gate.openai_demo','examples/agent_gate/openai_demo.py'],
 ['MCP','stable','MCP',['在本机启动工具服务，客户端自行决定是否调用。宿主仍要控制交付。','Expose tools over stdio. The client decides when to call them. Keep final delivery in the host.'],'python -m pip install ".[mcp]"','python -m connectors.smoke_mcp\noa-mcp --config connectors/host-policy.json','docs/connectors.md'],
 ['GitHub Actions','stable','GitHub Actions',['仓库签出后，按 README 的列名修改映射。PR 中标记数值或引用错误。','After checkout, map your README columns. The check annotates the offending PR lines.'],'actions/checkout@v6','- uses: longevitywxz/OmniAgent@v0.8.1\n  with:\n    source: results.csv\n    claims: README.md\n    keys: model:model,version:version\n    value: accuracy:accuracy\n    citation: ref','docs/action.md'],
 ['Python','adapt',null,['已有本机 Ollama 与模型时，替换名称再运行。无需远端推理。只想体验流程时运行离线演示。','Replace the name with a model already installed in local Ollama. No hosted provider required. Use demo for a model-free check.'],'python -m pip install .','omniagent demo\npython -m examples.local_agent --model YOUR_LOCAL_MODEL --out result.jsonl --constrained','examples/local_agent.py']
];
let currentPath=0;
function quickView(){
 const [recipe,status,name,desc,setup,code,path]=startRoutes[currentPath];
 $('quickTabs').innerHTML=startRoutes.map((route,i)=>`<button data-index="${i}" aria-pressed="${i===currentPath}" class="${i===currentPath?'current':''}">${esc(route[2]||t('localModel'))}</button>`).join('');
 $('intro').innerHTML=`<div class="toolbar"><h2>${esc(name||t('localModel'))}</h2><span class="tier">${esc(t(status))}</span></div>
 <p>${esc(dual(desc))}</p><small>${esc(t('setupHint'))}</small><pre>${esc(setup)}</pre><pre id="briefCode">${esc(code)}</pre>
 <div class="toolbar"><button id="briefCopy" class="go">${esc(t('copy'))}</button>
 <a href="https://github.com/longevitywxz/OmniAgent/blob/main/${path}">${esc(t('fullCase'))} ↗</a>
 ${currentPath<6?'<button id="toRecipe">'+esc(t('toRecipe'))+'</button>':''}</div>`;
 $('briefCopy').onclick=async()=>{try{await navigator.clipboard.writeText(code);$('briefCopy').textContent=t('copyOk')}catch{getSelection().selectAllChildren($('briefCode'));$('briefCopy').textContent=t('copyFallback')}};
 if($('toRecipe'))$('toRecipe').onclick=()=>{if(!data){location.hash='play';return}tab=recipe;noteState=null;codeTabs();location.hash='repro'}
}
$('quickTabs').onclick=e=>{if(e.target.dataset.index!==undefined){currentPath=Number(e.target.dataset.index);quickView()}};

function drawHealth(){
 $('health').innerHTML=Object.entries(health).map(([name,item])=>`<div><strong>${esc(name)}</strong><small class="${esc(item.status)}">${esc(t(item.status==='workflow'?'workflowFound':item.status))} ${esc(item.version||'')}</small></div>`).join('')
}
async function refreshHealth(){
 const n=++healthSeq;try{const info=await request('health');if(n===healthSeq){health=info;drawHealth()}}catch(e){if(n===healthSeq)problem(e)}
}
function drawNav(){
 const active=['quick','play','regression','metrics','feedback'].find(k=>!$(k).hidden)||($('connect').hidden?'play':'quick');
 const related=active==='quick'?[['integrations','#connect'],['Python SDK','#sdk'],['MCP Server','#mcp'],['REST API','#http'],['frameworks','#frameworks'],['GitHub Actions','#action'],['environmentDev','#versions']]:
 active==='play'?[['traces','#runs'],['strategy','#strategy'],['analysis','#analysis'],['history','#history'],['logs','#logs']]:
 active==='regression'?[['samples','#samples'],['history','#history'],['sdkSample','#repro']]:[];
 const items=rows=>rows.map(([key,target])=>`<a href="${target}" class="${location.hash===target?'active':''}">${esc(t(key))}</a>`).join('');
 $('devnav').innerHTML=
  (related.length?'<nav><strong>'+esc(t(active==='quick'?'connections':active==='play'?'workspaceDev':'regressionLab'))+'</strong>'+items(related)+'</nav>':'')+
  '<nav><strong>'+esc(t('resources'))+'</strong><a href="https://longevitywxz.github.io/OmniAgent/benchmark.html">'+(language==='zh'?'公开评测中心':'Public benchmarks')+' ↗</a><a href="https://longevitywxz.github.io/OmniAgent/guide.html">'+esc(t('docs'))+'</a><a href="https://github.com/longevitywxz/OmniAgent/blob/main/docs/developer-console.md">Console ↗</a></nav>';
}
function menu(open){$('menu').setAttribute('aria-expanded',open);$('devnav').classList.toggle('show',open)}
$('menu').onclick=()=>menu(!$('devnav').classList.contains('show'));
$('devnav').onclick=e=>{menu(false);if(e.target.hash===location.hash)route()};
function metrics(){
 const times=local.map(x=>x.timeline.at(-1).elapsed_ms).sort((a,b)=>a-b);
 const n=times.length,p=local.filter(x=>x.decision.allowed).length;
 const ms=n?((times[Math.floor((n-1)/2)]+times[Math.floor(n/2)])/2).toFixed(3):'—';
 $('metricsReport').innerHTML=`<p>${esc(t('session'))}</p><h3>${esc(t('totals',{n,p,b:n-p,ms}))}</h3>`+local.map(x=>`<div class="stat"><span>${esc(x.task)}</span><code>${esc(x.decision.code)}</code><span>${esc(x.timeline.at(-1).elapsed_ms)} ms</span></div>`).join('')
}
function route(){
 const id=location.hash.slice(1),indices={sdk:0,mcp:1,http:5,frameworks:2,action:6};
 const key=['quick','start-here'].includes(id)?'quick':['runs','history','samples','timeline','debug'].includes(id)?'runs':['metrics','feedback','regression'].includes(id)?id:['connect','logs','versions'].includes(id)||Object.hasOwn(indices,id)?'connect':'play';
 for(const k of ['play','runs','connect','metrics','quick','feedback','regression'])$(k).hidden=k!==key;
 window.consoleLab?.refresh();
 document.querySelectorAll('#console-nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+(key==='connect'?'quick':key==='runs'?'play':key)));
 drawNav();
 if(key==='quick'){quickView();window.scrollTo(0,0)}
 if(id==='analysis')$('result').scrollIntoView({block:'center'});
 if(id==='repro')$(data?'snippets':'start').scrollIntoView({block:'start'});
 if(key==='runs')traces();if(key==='metrics')metrics();
 if(key==='connect'&&!Object.keys(health).length)refreshHealth();
 if(id==='strategy'){$('visual').click();$('visual').focus();$('visual').scrollIntoView({block:'center'})}
 if(Object.hasOwn(indices,id)){
  const card=$('cards').children[indices[id]];card.tabIndex=-1;card.focus();card.scrollIntoView({block:'center'})
 }else if(id==='logs')$('connect').querySelector('[data-test="doctor"]').click();
 else if(id==='versions')$('connect').querySelector('[data-test="config"]').click();
 else if(['history','samples','metrics','play','runs','connect','timeline','playground','feedback','regression'].includes(id))window.scrollTo(0,0)
}
function codeTabs(){
 if(!data||!data.templates)return;
 const code=data.templates;
 const large=tab==='GitHub Actions'&&data.encoded.length>119000;
 const install={'Deep Agents':'[agents]','LangChain':'[agents]',LangGraph:'[agents]',MCP:'[mcp]','OpenAI SDK':'[openai]'};
 const cmd='pip install "omniagent-evidence'+(install[tab]||'')+'"'+(tab==='cURL'?' · curl':'');
 $('tabs').innerHTML=Object.keys(code).map(k=>`<button class="${tab===k?'current':''}">${esc(k)}</button>`).join('');
 $('code').textContent=large?t('accessError'):code[tab].replace('__CASE__',data.encoded);
 $('note').textContent=noteState?t(noteState):tab==='GitHub Actions'?t('workflow'):t('recipe',{install:cmd});
 $('copy').disabled=large
}

function applyLanguage(next,persist=false){
 if(!['zh','en'].includes(next))return;language=next;
 if(persist){manualLanguage=true;try{localStorage.setItem(localeKey,language)}catch{}}
 document.documentElement.lang=language==='zh'?'zh-CN':'en';document.title=t('documentTitle');
 for(const node of document.querySelectorAll('[data-i18n]'))node.textContent=t(node.dataset.i18n);
 for(const node of document.querySelectorAll('[data-i18n-placeholder]'))node.placeholder=t(node.dataset.i18nPlaceholder);
 $('console-nav').setAttribute('aria-label',t('consoleNav'));document.querySelector('.policy-kind')?.setAttribute('aria-label',t('policyFormat'));
 $('language').textContent=language==='zh'?'English':'中文';$('language').setAttribute('aria-label',t('switchLanguage'));$('language').title=t('switchLanguage');
 renderResult();if(data)codeTabs();if(diffActive)try{$('diff').textContent=compare()}catch{}
 traces(true);renderGuides();renderProbe();renderProblem();drawNav();quickView();metrics();refreshOptions();drawHealth();drawFlow();window.consoleLab?.refresh()
}
$('language').onclick=()=>applyLanguage(language==='zh'?'en':'zh',true);
window.addEventListener('storage',e=>{if(e.key===localeKey){manualLanguage=['en','zh'].includes(e.newValue);applyLanguage(manualLanguage?e.newValue:browserLanguage())}});
window.addEventListener('languagechange',()=>{if(!manualLanguage)applyLanguage(browserLanguage())});

window.addEventListener('hashchange',route);applyLanguage(language);load(initial);route();run();
fetch('/traces.jsonl').then(r=>r.text()).then(s=>{fixtures=s.trim()?s.trim().split('\n').map(line=>{const x=JSON.parse(line),keys=x.keys;return {task:x.id,policy:{source:x.source,keys,value:x.family==='ml'?'accuracy':'p95',unit:'unit',expected:x.source.slice(0,2).map(r=>Object.fromEntries(keys.map(k=>[k,r[k]])))},draft:x.draft,final:x.submitted,decision:x.final,prior:x.prior,issues:x.issues}}):[];traces(true)}).catch(problem);
