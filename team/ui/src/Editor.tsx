import Papa from 'papaparse'
import {useMemo, useState} from 'react'
import {Upload, Play, Trash2, FileText, Table2} from 'lucide-react'
import {empty, samples, type Submission} from './data'

export function FilePick({label="导入 CSV",set,fail,doc=false}:{label?:string;set:(value:string)=>void;fail:(text:string)=>void;doc?:boolean}) {
  return <label className="file"><Upload/>{label}<input type="file" accept={doc?".txt,.md":".csv"} onChange={async e=>{
    const file=e.currentTarget.files?.[0]; e.currentTarget.value=""
    if (!file) return
    if (file.size>262144) return fail("文件过大，请选择不超过 256 KiB 的文件。")
    try {
      const text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer())
      if(doc && text.length>32000) return fail("每份文档限 32,000 字。")
      set(text)
    } catch {fail("文件读取失败，请确认文件采用 UTF-8 编码。")}
  }}/></label>
}
const header=(s:string)=>Papa.parse<string[]>(s,{delimiter:",",preview:1}).data[0]||[]
export function Editor({draft:d,set,submit,busy,fail}:{draft:Submission;set:(x:Submission)=>void;submit:()=>void;busy:boolean;fail:(s:string)=>void}) {
  const [edited,touch]=useState(true)
  const src=useMemo(()=>header(d.source),[d.source]), claims=useMemo(()=>header(d.claims),[d.claims])
  const common=src.filter(c=>c && claims.includes(c))
  function change(patch:Partial<Submission>) {touch(true);set({...d,...patch})}
  function load(x:Submission){
    if(edited && (d.source||d.claims||d.title) && !samples.includes(d) && !confirm("替换当前草稿？未提交的改动会丢失。"))return
    set(x);touch(false);fail("")
  }
  function update(k:"source"|"claims",text:string) {
    const old=k==="source"?src:claims
    if(JSON.stringify(old)===JSON.stringify(header(text))) change({[k]:text})
    else change({[k]:text,keys:[],value:"",unit:null,citation:null})
  }
  const select=(k:"value"|"unit"|"citation",title:string)=><label>{title}
    <select value={d[k]||""} required={k==="value"} onChange={e=>change({[k]:e.target.value|| (k==="value"?"":null),keys:d.keys.filter(a=>a!==e.target.value)})}>
      <option value="">{k==="value"?"选择数值列":"不使用"}</option>
      {(k==="citation"?claims:common).map((v,i)=><option value={v} key={i} disabled={[d.unit,d.value,d.citation].includes(v)&&v!==d[k]}>{v}</option>)}
    </select>
  </label>
  return <form id="verify" onSubmit={e=>{
    e.preventDefault()
    if(!d.keys.length)return fail("请勾选至少一个匹配条件。")
    if([d.source,d.claims].some(s=>new Blob([s]).size>262144))return fail("每份 CSV 限 256 KiB。")
    submit()
  }}>
  <div className="line wrap"><span>载入示例</span>{samples.map(x=><button type="button" key={x.title} aria-pressed={x===d} onClick={()=>load(x)}>{x.title}</button>)}
  <button className="link end" type="button" onClick={()=>load(empty)}><Trash2/>清空</button></div>
  <label>任务名称<input required maxLength={80} placeholder="如 5 月华东销售复核" value={d.title} onChange={e=>change({title:e.target.value})}/></label>
  <div className="pair">{(["source","claims"] as const).map(k=><div key={k}>
    <div className="line"><label htmlFor={k}>{k==="source"?<Table2/>:<FileText/>} {k==="source"?"原始证据":"待核报告"}</label>
      <FilePick set={s=>update(k,s)} fail={fail}/></div>
    <textarea id={k} rows={4} required spellCheck={false} value={d[k]} onChange={e=>update(k,e.target.value)} placeholder={k==="source"?"商品,月份,订单量\n衬衫,3月,52":"商品,月份,订单量,引用\n衬衫,3月,53,1"}/>
  </div>)}</div>
  <small>两表用逗号分隔，同名列精确匹配。每表限 UTF-8、256 KiB、2,000 行及 32 列。引用从第 1 条数据开始计数。</small>
  <div className="trio">{select("value","核验指标")}{select("unit","单位列（可选）")}{select("citation","报告引用列（可选）")}</div>
  <fieldset><legend>匹配条件</legend>
  <div className="line wrap">{common.length?common.map((v,i)=>[d.unit,d.value,d.citation].includes(v)?null:<label key={i}>
    <input type="checkbox" checked={d.keys.includes(v)} onChange={e=>change({keys:e.target.checked?[...d.keys,v]:d.keys.filter(a=>a!==v)})}/>{v}</label>):<small>添加两表后可勾选共同列，也可从上方载入示例。</small>}
  </div></fieldset>
  <div className="line wrap"><small>选齐主体、日期和版本等条件。仅核验提交的行及所选字段。</small>
  <button disabled={busy} className="primary end"><Play/>提交核验</button></div>
  </form>
}
