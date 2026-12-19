import {useEffect,useState} from 'react'
import {Play, Upload, RotateCw, RefreshCw} from 'lucide-react'
import type {Actions} from './Panels'

type Case={prompt:string;expected:string}
type Score={passed:number;total:number;rows:(Case&{model:string;actual:string;ok:boolean;ms:number;error?:string})[]}
type Run=Score&{id:string;created:number;models:string[]}
type Models={models:{name:string;provider:string}[];usage:{name:string;calls:number;tokens:number;cost_usd:number;unknown:number}[]}
const fixture=JSON.stringify([{prompt:"Atlas",expected:"ATLAS"},{prompt:"v2",expected:"v2"}],null,2)

function ScoreTable({score}:{score:Score}){
  return <>
    <h3 role="status">{score.passed} / {score.total} 符合预期</h3>
    <div className="scroll"><table className="scores">
      <thead><tr><th>模型</th><th>输入</th><th>预期</th><th>实际</th><th>耗时 (ms)</th><th>判定</th></tr></thead>
      <tbody>{score.rows.map((r,i)=><tr key={i}><td>{r.model}</td><td>{r.prompt}</td><td>{r.expected}</td><td>{r.error||r.actual}</td><td>{r.ms}</td>
        <td>{r.ok?<span className="ok">符合</span>:<mark>{r.error?"调用失败":"不符"}</mark>}</td></tr>)}</tbody>
    </table></div>
  </>
}

export function Evaluate({api,run,busy,handle}:Actions){
  const [catalog,show]=useState<Models>(),[history,save]=useState<Run[]>()
  const [models,select]=useState(["echo","upper"]), [confirmed,ack]=useState(false)
  const [cases,edit]=useState(fixture),[score,report]=useState<Score>()
  const external=models.some(m=>!["echo","upper"].includes(m))
  async function refresh(){
    const [data,runs]=await Promise.all([api<Models>("models"),api<{runs:Run[]}>("evaluations")])
    show(data);save(runs.runs)
  }
  useEffect(()=>{refresh().catch(handle)},[])
  function update(text:string){
    edit(text);report(undefined);ack(false)
  }
  function replay(r:Run){
    const first=r.rows[0]?.model
    const template=r.rows.filter(row=>row.model===first).map(({prompt,expected})=>({prompt,expected}))
    if(!template.length) return
    if(!confirm("用这次运行的案例和模型替换当前内容？请重新确认后运行。"))return
    update(JSON.stringify(template,null,2));select(r.models.filter(name=>catalog?.models.some(m=>m.name===name)))
    window.scrollTo(0,0)
  }
  function evaluate(){
    let parsed:unknown
    try{parsed=JSON.parse(cases)}catch{throw new Error("案例需要合法的 JSON 数组。")}
    if(!Array.isArray(parsed)||parsed.length<1||parsed.length>10||
      parsed.some(c=>!c||typeof c!=="object"||Object.keys(c).length!==2||
        [c.prompt,c.expected].some(v=>typeof v!=="string"||!v.trim()||v.length>1000))) throw new Error("请输入 1–10 条案例，每条只含 prompt、expected 两个字段，各 1–1,000 字符。")
    return parsed
  }
  return <>
    <div className="line wrap"><p>对同一组案例比较 1–3 个模型。echo 返回原文，upper 转成大写，两者均为本地规则基线。</p>
      <button disabled={busy} onClick={()=>run(refresh)}><RefreshCw/>刷新模型</button></div>
    <form onSubmit={e=>{
      e.preventDefault()
      run(async()=>{
        const batch=evaluate()
        if(external&&!confirmed)throw new Error("请确认允许调用所选模型。")
        ack(false);report(undefined)
        report(await api<Score>("evaluate",{models,cases:batch,confirmed}))
        await refresh()
      })
    }}>
      <fieldset disabled={busy}>
        <legend>选择模型</legend>
        {!catalog&&<p>等候模型列表，可点击刷新重试。</p>}
        <div className="line wrap">{catalog?.models.map(m=><label key={m.name} className="choice">
          <input type="checkbox" checked={models.includes(m.name)} disabled={!models.includes(m.name)&&models.length>=3}
            onChange={e=>{select(e.target.checked?[...models,m.name]:models.filter(x=>x!==m.name));ack(false);report(undefined)}}/>
          {m.name} <small>{m.provider}</small>
        </label>)}</div>
      </fieldset>
      <div className="line wrap">
        <label htmlFor="cases">案例集 · JSON</label>
        <label className="file"><Upload/>导入 JSON<input type="file" disabled={busy} accept=".json" onChange={e=>{
          const f=e.target.files?.[0];e.target.value=""
          if(f)run(async()=>{
            if(f.size>180000)throw new Error("请导入不超过 180 KB 的案例集。")
            const text=new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer())
            update(text)
          })
        }}/></label>
        <button type="button" className="link end" disabled={busy} onClick={()=>{if(confirm("恢复两条示例并选择本地基线？")){update(fixture);select(["echo","upper"])}}}>恢复示例</button>
      </div>
      <textarea id="cases" value={cases} required rows={9} disabled={busy} spellCheck={false} onChange={e=>update(e.target.value)}/>
      <p>1–10 条案例，每条含 prompt 和 expected。运行记录会保存输入和输出，最多留存 20 次，请勿填入敏感信息。</p>
      {external&&<p><label><input type="checkbox" disabled={busy} checked={confirmed} onChange={e=>ack(e.target.checked)}/>允许将输入发送给管理员配置的所选模型，了解可能产生费用。</label></p>}
      <button className="primary" disabled={busy||!models.length||!catalog||external&&!confirmed}><Play/>{busy?"处理中…":"批量运行"}</button>
    </form>
    {score&&<article className="pad"><ScoreTable score={score}/></article>}
    <h2>调用统计</h2><p>仅汇总最近保留的 20 次运行，按管理员配置的单价估算费用。用量未知的调用不计入估算。</p>
    {catalog?.usage.length?<div className="scroll"><table><thead><tr><th>模型</th><th>调用次数</th><th>Token</th><th>用量未知次数</th><th>费用 (USD)</th></tr></thead>
      <tbody>{catalog.usage.map(m=><tr key={m.name}><td>{m.name}</td><td>{m.calls}</td><td>{m.tokens??"—"}</td><td>{m.unknown??"—"}</td><td>{m.cost_usd??"—"}</td></tr>)}</tbody></table></div>:<p>还没有用量记录。</p>}
    <h2>运行记录</h2>
    {!history?.length&&<p>提交一组案例后，可从这里查看结果或重新载入案例。</p>}
    {history?.map(r=><details key={r.id}>
      <summary>{new Date(r.created*1000).toLocaleString("zh-CN")} · {r.models.join(" / ")} · {r.passed}/{r.total}</summary>
      <ScoreTable score={r}/>
      <div className="line wrap pad"><button disabled={busy} onClick={()=>replay(r)}><RotateCw/>载入案例重放</button>
      <button disabled={busy} onClick={()=>{if(confirm("删除这次运行记录？"))run(async()=>{await api("evaluations/"+r.id+"/delete",{});report(undefined);await refresh()})}}>删除记录</button></div>
    </details>)}
  </>
}
