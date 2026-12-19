import {useState, useEffect} from 'react'
import {Upload, Play, FileImage, CheckCircle, X} from 'lucide-react'
import {FilePick} from './Editor'

export type Actions={
  api:<T,>(url:string,data?:unknown)=>Promise<T>
  run:(fn:()=>Promise<void>)=>Promise<void>
  busy:boolean
  handle:(e:unknown)=>void
}
const exampleCSV="model,version,seed,score\nAtlas,v1,10,90\nAtlas,v1,20,92\nAtlas,v1,30,94\nAtlas,v2,10,91\nAtlas,v2,20,93\nAtlas,v2,30,95"
const exampleMD="|model|version|mean|std|\n|---|---|---|---|\n|Atlas|v1|92.00|2.00|\n|Atlas|v2|93.00|1.00|"

export function Start({research,hide,sample,busy}:{research:()=>void;hide:()=>void;sample:boolean;busy:boolean}){
  return <div className="quick intro">
    <div className="line wrap">
      <div className="grow">
        <b>{sample?"已载入示例，可直接核验":"从两张 CSV 开始"}</b>
        <p>{sample?"运行后可查看差异与引用行，结果会保存在任务中心。":"导入原表和报告，选好核验指标与匹配条件，再提交核验。"}</p>
      </div>
      {sample&&<button className="trial" disabled={busy} type="submit" form="verify"><Play/>运行示例</button>}
      <button className="link dismiss" onClick={hide} aria-label="收起使用引导"><X/></button>
    </div>
    <small>复算多次实验的均值与标准差？</small><button className="link" onClick={research}>前往科研复核</button>
  </div>
}

type Paper={passed:number;total:number;rows:{model:string;version:string;n:number;mean:string;std:string;status:string;reason:string}[]}
export function Research({api,run,busy,handle}:Actions){
  const [csv,source]=useState(exampleCSV),[markdown,table]=useState(exampleMD)
  const [result,show]=useState<Paper>()
  function update(text:string,target:(value:string)=>void){target(text);show(undefined)}
  return <>
    <p>按模型和版本汇总不同随机种子的结果，核对 Markdown 表格中的均值和样本标准差。示例故意写错了 v2 的标准差。</p>
    <form onSubmit={e=>{e.preventDefault();show(undefined);run(async()=>show(await api<Paper>("research",{csv,markdown})))}}>
      <div className="line wrap">
        <b>实验记录与论文表格</b>
        <button type="button" className="end" disabled={busy} onClick={()=>{
          if((csv!==exampleCSV||markdown!==exampleMD)&&!confirm("用示例替换输入内容？"))return
          source(exampleCSV);table(exampleMD);show(undefined)
        }}>重载示例</button>
      </div>
      <div className="pair">
        <div><div className="line"><label htmlFor="paper-csv">原始 CSV</label><FilePick set={t=>update(t,source)} fail={e=>handle(new Error(e))}/></div>
          <textarea spellCheck={false} id="paper-csv" disabled={busy} required rows={9} value={csv} onChange={e=>update(e.target.value,source)}/>
          <small>列名为 model,version,seed,score。每组至少提供两个不同种子。</small>
        </div>
        <div><div className="line"><label htmlFor="paper-md">Markdown 表格</label><FilePick doc label="导入 MD" set={t=>update(t,table)} fail={e=>handle(new Error(e))}/></div>
          <textarea spellCheck={false} id="paper-md" disabled={busy} required rows={9} value={markdown} onChange={e=>update(e.target.value,table)}/>
          <small>列名为 model、version、mean、std。请保留两位小数。</small>
        </div>
      </div>
      <div className="line wrap pad"><small>只复算提交的数据。请另行核对实验来源与配置。</small>
        <button className="primary end" disabled={busy}><Play/>复算论文表格</button></div>
    </form>
    {result&&<article className="pad"><h2 role="status">{result.passed} / {result.total} 组匹配</h2>
      <div className="scroll"><table>
        <thead><tr><th>模型</th><th>版本</th><th>种子数</th><th>复算均值</th><th>样本标准差</th><th>判定</th><th>依据</th></tr></thead>
        <tbody>{result.rows.map((r,i)=><tr key={i}><td>{r.model}</td><td>{r.version}</td><td>{r.n??"—"}</td><td>{r.mean??"—"}</td><td>{r.std??"—"}</td>
          <td>{r.status==="MATCH"?<span className="ok"><CheckCircle/> 匹配</span>:<mark>{r.status==="MISSING"?"缺失":"复核"}</mark>}</td><td>{r.reason}</td></tr>)}</tbody>
      </table></div></article>}
  </>
}

type Recognition={text:string;numbers:string[];lines:{text:string;box:unknown;confidence:number}[];vlm:string;sha256:string;width:number;height:number}
export function Vision({api,run,busy,insert}:Actions&{insert:(s:string)=>void}){
  const [file,setFile]=useState<File>(),[mode,setMode]=useState("ocr"),[result,show]=useState<Recognition>()
  const [error,warning]=useState(""),[confirmed,ack]=useState(false)
  function load(f?:File){
    warning("");ack(false);show(undefined);setFile(undefined)
    if(!f)return
    if(!["image/png","image/jpeg"].includes(f.type)||!f.size||f.size>1048576)return warning("请选择不超过 1 MiB 的 PNG 或 JPEG 图片。")
    setFile(f)
  }
  function submit(){
    if(!file)return
    const vlm=mode==="vlm"
    if(vlm&&!confirm("允许向管理员配置的视觉模型发送这张图片？可能产生费用，请先移除敏感信息。"))return
    show(undefined);ack(false)
    run(async()=>{
      const image=await new Promise<string>((resolve,reject)=>{
        const r=new FileReader()
        r.onload=()=>resolve(String(r.result).split(",")[1])
        r.onerror=()=>reject(new Error("无法读取图片，请重新选择。"))
        r.readAsDataURL(file)
      })
      show(await api<Recognition>("vision",{mode,image,confirmed:vlm}))
    })
  }
  return <details><summary><FileImage/> 从图片提取文字</summary>
    <p>上传 PNG 或 JPEG，最多 1 MiB。识别的数字、表头和单位须与图片逐项核对后再保存。</p>
    <div className="line wrap"><label className="file"><Upload/>选择图片<input type="file" disabled={busy} accept="image/png,image/jpeg" onChange={e=>{load(e.target.files?.[0]);e.target.value=""}}/></label>
      <small>{file?.name||"未选择图片"}</small></div>
    {error&&<p role="alert">{error}</p>}
    <div className="line wrap">
      <label className="grow">识别方式<select value={mode} disabled={busy} onChange={e=>{setMode(e.target.value);show(undefined);ack(false)}}>
        <option value="ocr">OCR 文字识别</option><option value="vlm">视觉模型辅助（需管理员配置）</option>
      </select></label>
      <button className="primary" disabled={busy||!file} onClick={submit}>{busy?"处理中…":"识别图片"}</button>
    </div>
    {result&&<>
      <p role="status"><mark>待人工复核</mark>　{result.width} × {result.height} 像素</p>
      <p>识别数字　{result.numbers.join("、")||"未提取到数字"}</p>
      <pre className="excerpt">{result.text||"没有可填入的文字。"}</pre>
      {result.vlm&&<blockquote>视觉模型辅助说明（不写入正文）<p>{result.vlm}</p></blockquote>}
      <details><summary>识别行与来源摘要</summary><p>SHA-256　{result.sha256}</p>
        {result.lines.map((l,i)=><p key={i}>{l.text}<br/><small>位置 {JSON.stringify(l.box)} · 置信度 {l.confidence??"未知"}</small></p>)}</details>
      {result.text&&<div className="line wrap"><label><input type="checkbox" checked={confirmed} onChange={e=>ack(e.target.checked)}/>我已对照原图核对文字</label>
        <button disabled={!confirmed||busy} onClick={()=>insert(result.text)}>填入下方正文</button></div>}
    </>}
  </details>
}

type Review={reviewed:number;agreed:number;disagreed:number;duplicates:number;eligible:number;reason:string}
type Trial={cycles:number;active_days:number;finished:number;feedback:number}
export function Reviews({api,run,busy,handle}:Actions){
  const [stats,show]=useState<Review>(),[trial,log]=useState<Trial>()
  useEffect(()=>{api<Trial>("trial").then(log).catch(handle)},[])
  return <>
    <h2>我的试用记录</h2>
    {trial&&<dl>{Object.entries({"周期":trial.cycles,"活跃天数":trial.active_days,"已完成":trial.finished,"已反馈":trial.feedback}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}
    <p>以下仅汇总本人已提交的反馈。重复记录与意见分歧需另行审核，当前不用于训练。</p>
    <button disabled={busy} onClick={()=>run(async()=>show(await api<Review>("calibration",{})))}>审核我的反馈</button>
    {stats&&<><dl className="pad">{Object.entries({"已审阅":stats.reviewed,"同意":stats.agreed,"不同意":stats.disagreed,"重复":stats.duplicates,"符合条件":stats.eligible}).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <p role="status">{stats.reason}</p></>}
  </>
}
