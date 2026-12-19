import {useEffect, useState} from 'react'
import {FolderPlus, Send, RefreshCw, Users, UserPlus} from 'lucide-react'
import type {Job} from './data'
import type {Actions} from './Panels'

const roles={owner:"负责人",editor:"编辑",viewer:"只读"}
type Project={
  id:string;title:string;org:string;role:keyof typeof roles
  members:{username:string;role:keyof typeof roles}[]
  reports:{id:string;title:string;author:string;passed:number;total:number;created:number}[]
  events:{actor:string;action:string;created:number}[]
}
const date=(t:number)=>new Date(t*1000).toLocaleString("zh-CN",{hour12:false})

export function Collaboration({api,run,busy,handle,jobs,initial,username}:Actions&{jobs:Job[];initial?:string;username:string}){
  const [projects,setProjects]=useState<Project[]>(), [chosen,select]=useState("")
  const [title,setTitle]=useState(""), [org,setOrg]=useState("")
  const [feedback,tell]=useState(""), [user,invite]=useState(""), [role,grant]=useState("viewer")
  const [job,pick]=useState(initial||"")
  const active=projects?.find(p=>p.id===chosen) || projects?.[0]
  const load=()=>api<{projects:Project[]}>("projects").then(d=>{setProjects(d.projects);return d.projects})
  useEffect(()=>{load().catch(handle)},[])
  const publishable=jobs.filter(j=>j.status==="done")
  function grantAccess(username:string,role:string) {
    if(!active||!username.trim())return
    if(role==="remove"&&!confirm("从当前项目移除 "+username+"？"))return
    run(async()=>{
      tell("")
      await api("projects/"+active.id+"/members",{username:username.trim(),role})
      invite("");grant("viewer")
      await load()
      tell(role==="remove"?"已移除成员。":"已更新成员权限。")
    })
  }
  function publish(){
    if(!active||!job||!confirm("项目所有成员都能看到任务标题、发布人、时间及通过条数。删除个人任务不会移除摘要，请确认标题可以共享。"))return
    run(async()=>{
      tell("")
      await api("projects/"+active.id+"/publish",{job})
      pick("")
      await load()
      tell("核验摘要已发布。")
    })
  }
  return <>
    <div className="line wrap">
      <p>摘要含任务标题、账号、时间和通过条数。删除个人任务后，项目内的摘要仍须单独撤回。</p>
      <button disabled={busy} onClick={()=>run(async()=>{await load();tell("")})}><RefreshCw/>刷新项目</button>
    </div>
    <details key={projects?.length===0?"first":"add"} open={projects?.length===0}>
      <summary><FolderPlus/> 创建项目</summary>
      <form onSubmit={e=>{
        e.preventDefault()
        run(async()=>{
          tell("")
          await api("projects",{title:title.trim(),org:org.trim()})
          const data=await load()
          select(data.find(p=>p.title===title.trim()&&p.org===org.trim()&&p.role==="owner"&&!projects?.some(old=>old.id===p.id))?.id||"")
          setTitle("");setOrg("");invite("");grant("viewer");tell("项目已创建。")
        })
      }}>
        <div className="pair">
          <label>组织名称<input required maxLength={80} value={org} onChange={e=>setOrg(e.target.value)} placeholder="例如 数据分析组"/></label>
          <label>项目名称<input required maxLength={80} value={title} onChange={e=>setTitle(e.target.value)} placeholder="例如 十二月运营复盘"/></label>
        </div>
        <button disabled={busy||!title.trim()||!org.trim()} className="primary">创建项目</button>
      </form>
    </details>
    <p role="status">{feedback}</p>
    {!projects?<p>等待获取项目，可点击刷新重试。</p>:!active?<p>暂无可见项目。可以创建项目，或请负责人添加你的用户名。</p>:<>
      <div className="line wrap">
        <label className="grow">当前项目
          <select disabled={busy} value={active.id} onChange={e=>{select(e.target.value);tell("");invite("");grant("viewer");pick("")}}>
            {projects.map(p=><option value={p.id} key={p.id}>{p.org} / {p.title} · {roles[p.role]}</option>)}
          </select>
        </label>
        <span className="chip"><Users/>{active.members.length} 人 · {roles[active.role]}</span>
      </div>
      <article key={active.id}>
        <h2>已共享的核验摘要</h2>
        {active.role!=="viewer"?<div className="line wrap">
          <label className="grow">本人已完成的任务
            <select disabled={busy} value={job} onChange={e=>pick(e.target.value)}>
              <option value="">{publishable.length?"选择任务":"暂无已完成的核验"}</option>
              {publishable.map(j=><option value={j.id} key={j.id}>{j.title} · {date(j.created)}</option>)}
            </select>
          </label>
          <button disabled={busy||!publishable.some(j=>j.id===job)} onClick={publish} className="primary"><Send/>发布摘要</button>
        </div>:<p>当前为只读权限。编辑或负责人可以发布任务摘要。</p>}
        {active.reports.length?<div className="scroll"><table>
          <thead><tr><th>标题</th><th>通过 / 总计</th><th>发布人</th><th>发布时间</th><th>操作</th></tr></thead>
          <tbody>{active.reports.map(r=><tr key={r.id}><td>{r.title}</td><td>{r.passed===r.total?<strong>{r.passed} / {r.total}</strong>:<mark>{r.passed} / {r.total}</mark>}</td><td>{r.author}</td><td>{date(r.created)}</td>
            <td>{active.role==="owner"||username===r.author?<button disabled={busy} onClick={()=>{
              if(confirm("撤回这条共享摘要？个人任务不受影响。"))run(async()=>{
                await api("projects/"+active.id+"/reports/"+r.id+"/delete",{})
                await load();tell("已撤回摘要。")
              })
            }}>撤回</button>:"—"}</td></tr>)}</tbody>
        </table></div>:<p>这个项目还没有人发布摘要。</p>}
      </article>
      <h2>项目成员</h2>
      {active.role==="owner"&&<form onSubmit={e=>{e.preventDefault();grantAccess(user,role)}}>
        <div className="pair">
          <label>已开通的用户名<input required value={user} maxLength={48} onChange={e=>invite(e.target.value)}/></label>
          <label>成员权限<select value={role} onChange={e=>grant(e.target.value)}><option value="viewer">只读 · 查看摘要</option><option value="editor">编辑 · 可发布本人摘要</option></select></label>
        </div>
        <button className="primary" disabled={busy||!user.trim()}><UserPlus/>添加或更新成员</button>
      </form>}
      {active.members.map(m=><div className="line wrap row" key={m.username}><b>{m.username}</b><small>{roles[m.role]}</small>
        {active.role==="owner"&&m.role!=="owner"&&<>
          <button disabled={busy} className="end" onClick={()=>grantAccess(m.username,m.role==="editor"?"viewer":"editor")}>改为{m.role==="editor"?"只读":"编辑"}</button>
          <button disabled={busy} onClick={()=>grantAccess(m.username,"remove")}>移除</button></>}
      </div>)}
      <details><summary>操作记录（{active.events.length}）</summary>
        {active.events.map((e,i)=><p key={i}><small>{date(e.created)}</small>　<b>{e.actor}</b>　{e.action}</p>)}
      </details>
    </>}
  </>
}
