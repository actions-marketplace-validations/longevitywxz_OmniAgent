import {useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {LogOut, Library, Network, ListChecks, Plus, ChartColumn, Search, Download, ArrowUpRight, ShieldCheck, RefreshCw} from 'lucide-react'
import {type Session,type Document,type Job,type Answer,type Catalog,type Stats,type Submission,request,Expired,samples} from './data'
import {Editor, FilePick} from './Editor'
import {FlaskConical, Users, Split} from 'lucide-react'
import {Start, Research, Vision, Reviews} from './Panels'
import {Collaboration} from './Collaboration'
import {Evaluate} from './Evaluate'
import {Delivery} from './Delivery'
import {PackageCheck} from 'lucide-react'
import './style.css'

import {brand,Proof} from './Identity'
import {Eye,EyeOff,PanelLeft,BookOpen,UserRound,CircleAlert,CircleCheck} from 'lucide-react'
const channel=typeof BroadcastChannel==="function"?new BroadcastChannel("oa-team-session"):null
const message=(e:unknown)=>e instanceof TypeError?"服务暂时无法连接，请检查网络后重试。":String(e instanceof Error?e.message:e)
const notice=(msg:string)=>msg && <p role="alert">{msg}</p>

function App(){
  const [user,setUser]=useState<Session|null>(),[error,warn]=useState(""),[busy,wait]=useState(false)
  const [visible,reveal]=useState(false)
  const revision=useRef(0)
  function reset(msg=""){
    revision.current++;reveal(false);setUser(null);warn(msg);wait(false)
  }
  useEffect(()=>{
    const stamp=revision.current
    request<Session>("me").then(u=>{if(stamp===revision.current)setUser(u)}).catch(e=>{if(stamp===revision.current)reset(e instanceof Expired?"":message(e))})
    if(channel)channel.onmessage=()=>reset("账户状态发生变化，请重新登录。")
    window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()})
  },[])
  if(user===undefined)return <p>正在连接工作台…</p>
  if(user)return <Workspace key={user.csrf} user={user} reset={msg=>{if(!msg)channel?.postMessage("logout");reset(msg)}}/>
  return <main className="login">
    <section className="cover"><div className="story">
      {brand}
      <h1>从报告的一行数字，<br/>回到原始证据。</h1>
      <Proof/>
    </div></section>
    <form onSubmit={async e=>{
      e.preventDefault();wait(true);warn("")
      const form=new FormData(e.currentTarget)
      const stamp=revision.current
      try{
        const u=await request<Session>("login",undefined,Object.fromEntries(form))
        if(stamp===revision.current){setUser(u);channel?.postMessage("login")}
      }catch(e){warn(message(e))} finally{wait(false)}
    }}>
    <h2>登录团队工作台</h2><p>使用管理员为你开通的账户。</p>
    <label>用户名<input required name="username" autoComplete="username"/></label>
    <label htmlFor="password">密码</label>
    <div className="password"><input required id="password" type={visible?"text":"password"} name="password" autoComplete="current-password"/>
    <button className="link" type="button" aria-label={visible?"隐藏密码":"显示密码"} onClick={()=>reveal(!visible)}>{visible?<EyeOff/>:<Eye/>}</button></div>
    {notice(error)}<button disabled={busy} className="primary">{busy?"正在登录…":"登录"}</button>
    <small><ShieldCheck/>任务与知识库按账户分开保存。</small>
    <a className="demo" href="https://longevitywxz.github.io/OmniAgent/#local" target="_blank" rel="noopener noreferrer">暂无账号？试用公开 CSV 演示 <ArrowUpRight/></a></form>
  </main>
}
const pages=["新建核验","任务中心","知识库","评测中心","MCP 目录","科研复核","协作项目","模型对比","终稿验收"]
const icons=[Plus,ListChecks,Library,ChartColumn,Network,FlaskConical,Users,Split,PackageCheck]
const labels={queued:"排队中",running:"核验中",done:"已完成",failed:"失败",cancelled:"已取消"}
const date=(ts:number)=>new Date(ts*1000).toLocaleString("zh-CN",{hour12:false})
const active=(j:Job)=>j.status==="queued"||j.status==="running"
type Feedback={verdict:"agree"|"disagree";note:string}
type Detail=Job&{feedback?:Feedback}
function Workspace({user,reset}:{user:Session;reset:(s?:string)=>void}){
  type Run={version:string;passed:number;rows:{label:string;claim:string;expected:string;actual:string}[]}
  const [suite,report]=useState<Run>()
  const [guide,explain]=useState(true),[initial,share]=useState<string>()
  const [page,show]=useState(0),[jobs,list]=useState<Job[]>([]),[job,view]=useState<Detail>(),[stats,update]=useState<Stats>()
  const [draft,edit]=useState<Submission>(samples[0]),[error,warn]=useState(""),[busy,wait]=useState(false)
  const [docs,files]=useState<Document[]>([]),[answer,result]=useState<Answer>(),[catalog,tools]=useState<Catalog>()
  const [doc,write]=useState(""),[title,name]=useState(""),[query,ask]=useState("")
  const [note,comment]=useState(""),[reply,say]=useState(""),[comparison,compare]=useState("")
  const api=<T,>(url:string,data?:unknown)=>request<T>(url,user.csrf,data)
  const actions={api,run,busy,handle}
  function handle(e:unknown){if(e instanceof Expired) reset(e.message);else warn(message(e))}
  async function run(fn:()=>Promise<void>){
    if(busy)return
    warn("");wait(true)
    try {await fn()}catch(e){handle(e)}finally{wait(false)}
  }
  function navigate(p:number,shared?:string){
    share(shared)
    show(p);warn("");view(undefined);say("");compare("");window.scrollTo(0,0)
  }
  async function refresh(){
    const [j,s]=await Promise.all([api<{jobs:Job[]}>("jobs"),api<Stats>("stats")])
    list(j.jobs);update(s)
  }
  async function getDocs(){files((await api<{docs:Document[]}>("docs")).docs)}
  async function open(id:string){
    const j=await api<Detail>("jobs/"+id)
    navigate(1);view(j);comment(j.feedback?.note||"")
  }
  useEffect(()=>{
    refresh().catch(handle)
    if(page===2)getDocs().catch(handle)
    if(page===4)api<Catalog>("catalog").then(tools).catch(handle)
  },[page])
  useEffect(()=>{
    if(busy||!(job&&active(job)||jobs.some(active)))return
    let valid=true
    const timer=setTimeout(async()=>{
      try{
        if(job&&active(job)){
          const j=await api<Detail>("jobs/"+job.id)
          if(valid)view(j)
        }
        if(valid)await refresh()
      }catch(e){handle(e)}
    },1500)
    return ()=>{valid=false;clearTimeout(timer)}
  },[busy,job,jobs])
  function change(j:Job,verb:string){
    if(verb==="delete"&&!confirm("确定删除此任务及其历史记录？"))return
    run(async()=>{await api("jobs/"+j.id+"/"+verb,{});navigate(1);await refresh()})
  }
  const history=<div>{!jobs.length?<article className="empty"><ListChecks/><p>还没有任务。试试用销售周报核对金额与引用。</p><button disabled={busy} onClick={()=>navigate(0)}><Plus/>前往新建核验</button></article>:jobs.map(j=>
    <button key={j.id} disabled={busy} className="task" onClick={()=>run(()=>open(j.id))}><b>{j.title}</b><small>{date(j.created)}</small><span>{labels[j.status]}</span></button>)}</div>
  function feedback(j:Job,verdict:Feedback["verdict"]){
    run(async()=>{
      await api("jobs/"+j.id+"/feedback",{verdict,note})
      view({...j,feedback:{verdict,note}})
      say("反馈已保存。")
    })
  }
  return <div className="shell">
    <aside>{brand}<nav aria-label="工作台">{[0,1,8,5,2,6,3,7,4].map(i=>{
      const p=pages[i]
      const Icon=icons[i]
      return <button key={p} aria-current={i===page?"page":undefined} disabled={busy} onClick={()=>navigate(i)}><Icon/>{p}</button>
    })}</nav><small>Team Web · 0.16.0</small></aside>
    <main><header className="line"><span><PanelLeft/> 团队工作台</span><b className="end"><UserRound/>{user.username}</b><button disabled={busy} onClick={()=>run(async()=>{await api("logout",{});reset()})}><LogOut/>退出</button></header>
    <section className="content" aria-busy={busy}>
    <div className="line"><h1>{job?"核验详情":pages[page]}</h1>
      {page===0&&<button className="link" aria-expanded={guide} onClick={()=>explain(!guide)}><BookOpen/>{guide?"收起引导":"使用引导"}</button>}
      {(page===1||page===3)&&<button disabled={busy} onClick={()=>run(async()=>{await refresh();if(job)await open(job.id)})}><RefreshCw/>刷新</button>}
    </div>
    {notice(error)}
    {page===0&&guide&&<Start research={()=>navigate(5)} hide={()=>explain(false)} sample={samples.includes(draft)} busy={busy}/>}
    {page===8&&<Delivery {...actions}/>}
    {page===5&&<Research {...actions}/>}
    {page===6&&<Collaboration {...actions} jobs={jobs} initial={initial} username={user.username}/>}
    {page===7&&<Evaluate {...actions}/>}
    {page===0&&<Editor draft={draft} set={edit} fail={warn} busy={busy} submit={()=>run(async()=>{
      const j=await api<Job>("jobs",draft)
      await open(j.id);await refresh()
    })}/>}
    {page===1&&(!job?history:<article>
      <div className="line wrap"><button onClick={()=>navigate(1)}>返回任务列表</button>
      <button onClick={()=>{edit(job.input);navigate(0)}}>复制到新任务</button>
      {active(job)?<button onClick={()=>change(job,"cancel")}>取消任务</button>:<>
      {job.status!=="done"&&<button onClick={()=>change(job,"retry")}>重试</button>}
      <button onClick={()=>change(job,"delete")}>删除任务</button></>}</div>
      <h2>{job.title}</h2><small>{date(job.created)}　{labels[job.status]}　{job.cached?"命中缓存":""}</small>
      {notice(job.error||"")}
      {job.result&&<>
      <div className="line wrap"><h3 className={job.result.allowed?"verdict":"verdict review"}>{job.result.allowed?<CircleCheck/>:<CircleAlert/>}{job.result.allowed?"通过":"需复核"}　{job.result.passed} / {job.result.total} 行通过</h3>
      <button disabled={busy} onClick={()=>navigate(6,job.id)}><Users/>共享至项目</button>
      <button onClick={()=>{
        const url=URL.createObjectURL(new Blob([JSON.stringify(job,null,2)],{type:"application/json"}))
        const a=document.createElement("a")
        a.download="review-"+job.id+".json";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)
      }}><Download/>导出完整记录</button></div>
      <small>记录包含两份输入表及反馈，请按需分享。</small>
      <div className="scroll"><table className="receipt"><thead><tr><th>报告行</th><th>原表行</th><th>判定</th><th>依据</th></tr></thead><tbody>
      {job.result.rows.map((r,i)=><tr key={i}><td>{i+1}</td><td>{r.source==null?"—":r.source+1}</td><td>{r.status==="COMPLETE"?<span className="ok">通过</span>:<mark>复核</mark>}</td><td>{r.reason}{r.suggestion!=null&&r.suggestion!==r.source&&<b> 建议引用第 {r.suggestion+1} 条</b>}</td></tr>)}
      </tbody></table></div></>}
      <details><summary>原始证据与待核报告</summary><div className="pair"><pre>{job.input.source}</pre><pre>{job.input.claims}</pre></div></details>
      <details open><summary>执行轨迹</summary>{job.trace?.map((s,i)=><p key={i}>{s.step}　{s.ms} ms</p>)}</details>
      {job.result&&<>
      <h3>比较同一份报告</h3>
      <select aria-label="选择另一个任务" disabled={busy} value="" onChange={e=>{
        const other=e.target.value;compare("")
        if(other)run(async()=>{
          const r=await api<{changed:number;total:number}>("jobs/"+job.id+"/compare",{other})
          compare(r.total+" 条中有 "+r.changed+" 条结论变化")
        })
      }}><option value="">选择另一条已完成的任务</option>{jobs.filter(j=>j.id!==job.id&&j.status==="done").map(j=><option key={j.id} value={j.id}>{j.title} {date(j.created)}</option>)}</select>
      <p role="status">{comparison}</p>
      <label>核验反馈（仅保留最近一次，不用于训练）<input value={note} maxLength={500} onChange={e=>{comment(e.target.value);say("")}} placeholder="可填写原因"/></label>
      <div className="line wrap">{(["agree","disagree"] as const).map(v=><button key={v} aria-pressed={job.feedback?.verdict===v} onClick={()=>feedback(job,v)}>{v==="agree"?"同意":"不同意"}</button>)}<span role="status">{reply}</span></div></>}
    </article>)}
    {page===2&&<><form onSubmit={e=>{e.preventDefault();result(undefined);run(async()=>result(await api<Answer>("search",{query})))}}>
    <label>在我的文档中检索<input required disabled={busy} maxLength={256} placeholder="输入关键词或问题" value={query} onChange={e=>{ask(e.target.value);result(undefined)}}/></label>
    <button className="primary" disabled={busy}><Search/>检索</button>
    {answer&&<><p>{answer.answer||"未找到匹配内容，试试其他关键词。"}</p>{answer.hits.map((h,i)=><blockquote key={i}><b>{h.title}</b>　{h.start}–{h.end}<p>{h.text}</p></blockquote>)}</>}
    {answer?.retrieval&&<p>{answer.retrieval.mode==="hybrid"?"混合检索":"词面检索"} · 新建索引 {answer.retrieval.indexed} · 复用 {answer.retrieval.reused}<br/>{answer.retrieval.reason}</p>}
    {!!answer?.related?.length&&<details><summary>查看语义候选（仅供找线索，不能当作答案）</summary>{answer.related.map((h,i)=><blockquote key={i}><b>{h.title}</b>　{h.start}–{h.end}<p>{h.text}</p></blockquote>)}</details>}
    </form>
    <Vision {...actions} insert={s=>{
      if(doc&&!confirm("用识别结果替换当前文档草稿的正文？"))return
      write(s)
      const box=document.getElementById("doc")
      const panel=box?.closest("details")
      if(panel)panel.open=true
      box?.focus()
    }}/>
    <details open><summary>添加文档</summary><form onSubmit={e=>{e.preventDefault();run(async()=>{
      await api("docs",{title,text:doc});name("");write("");result(undefined);await getDocs()
    })}}>
    <label>标题<input required maxLength={80} value={title} onChange={e=>name(e.target.value)}/></label>
    <div className="line"><label htmlFor="doc">正文（最多 32,000 字）</label><FilePick doc set={write} fail={warn} label="导入 TXT / MD"/></div>
    <textarea id="doc" required value={doc} rows={5} maxLength={32000} onChange={e=>write(e.target.value)}/>
    <button className="primary" disabled={busy}>保存文档</button></form></details>
    <h2>我的文档（{docs.length}）</h2>{docs.map(d=><div key={d.id} className="line row"><b>{d.title}</b><button disabled={busy} onClick={()=>{if(confirm("确定删除此文档？"))run(async()=>{await api("docs/"+d.id+"/delete",{});result(undefined);await getDocs()})}}>删除</button></div>)}</>}
    {page===3&&<>
      <a href="https://longevitywxz.github.io/OmniAgent/benchmark.html#compare" target="_blank" rel="noopener noreferrer">打开公开评测与系统对比 <ArrowUpRight/></a>
      <p>打开外部评测页时不会发送你的任务。选择下方已完成的任务，可比较相同报告的核验结论。</p>
      <button disabled={busy} onClick={()=>navigate(7)}><Split/>前往模型对比</button>
      <h2>本机回归 · 引用与版本</h2>
      <p>使用 MCP 公开示例调用同一个 compare_tables 核验器，检查正确引用、同值错版本、数值不符和缺失引用。仅用构造样本。</p>
      <button className="primary" disabled={busy} onClick={()=>run(async()=>report(await api<Run>("benchmark",{})))}>运行 4 条回归</button>
      {suite&&<><p role="status">v{suite.version} · {suite.passed} / {suite.rows.length} 符合预期</p>
      <div className="scroll"><table><thead><tr><th>案例</th><th>提交行</th><th>预期</th><th>实际</th></tr></thead>
      <tbody>{suite.rows.map(r=><tr key={r.label}><td>{r.label}</td><td>{r.claim}</td><td>{r.expected}</td><td>{r.actual}</td></tr>)}</tbody></table></div></>}
      <h2>我的运行统计</h2>
      {stats&&<dl>{Object.entries({"缓存命中":stats.hits,"缓存未命中":stats.misses,"排队中":stats.queued,"核验中":stats.running,"已完成":stats.done,"平均耗时 (ms)":stats.avg_ms}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
      <Reviews {...actions}/>
      <h2>任务记录</h2>{history}</>}
    {page===4&&<>
      <a href="https://github.com/longevitywxz/OmniAgent/blob/main/docs/mcp-catalog.md" target="_blank" rel="noopener noreferrer">查看 MCP 接入指南 <ArrowUpRight/></a>
      {catalog&&[catalog.tools,catalog.resources,catalog.prompts].map((items,i)=><section key={i}><h2>{["工具","资源","提示词"][i]}（{items.length}）</h2>{items.map(item=><div className="row" key={item.uri||item.name}><b>{item.name}</b> {item.uri}<p>{item.description}</p><details><summary>{["查看参数结构","查看资源内容","查看中英文提示词"][i]}</summary><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",maxHeight:340,overflow:"auto"}}>{JSON.stringify(item.preview,null,2)}</pre></details></div>)}</section>)}</>}
    </section></main>
  </div>
}
createRoot(document.getElementById("root")!).render(<App/>)
