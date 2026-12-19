import {useEffect,useState} from 'react'
import {Download, FileCheck2, LockKeyhole, Upload} from 'lucide-react'
import type {Actions} from './Panels'
import {sample} from './sample-delivery'

type Result={allowed:boolean;code:string;task_sha?:string;bundle_sha?:string;records?:number;groups?:number;
  issues:{file:string;reason:string;code:string;line?:number;record?:number;field?:string}[]}
type Pin={id:string;task_sha:string;created:number;checks:number;latest:Result|null}
type Key=keyof typeof sample
type Material={name:string;bytes:string}
const inputs:Key[]=['policy','orders','rates']
const finals:Key[]=['report.json','report.csv','report.md']
const label={policy:'核验策略',orders:'数量表 · orders',rates:'费率表 · rates','report.json':'JSON 及逐行引用','report.csv':'CSV 汇总','report.md':'Markdown 报告'}
const names={policy:'policy.json',orders:'orders.csv',rates:'rates.csv',...Object.fromEntries(finals.map(k=>[k,k]))} as Record<Key,string>

function download(data:Result){
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  const a=document.createElement('a');a.href=url;a.download='delivery-receipt.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(url),3000)
}

export function Delivery({api,run,busy,handle}:Actions){
  const [data,set]=useState<Partial<Record<Key,Material>>>({})
  const [items,list]=useState<Pin[]>([])
  const [id,select]=useState('')
  const [result,show]=useState<Result>()
  const [demo,mode]=useState('')
  const active=items.find(x=>x.id===id)
  const refresh=async()=>list((await api<{items:Pin[]}>('deliveries')).items)
  useEffect(()=>{refresh().catch(handle)},[])
  function load(bad:boolean){
    show(undefined)
    const next=Object.fromEntries((Object.keys(sample) as Key[]).map(k=>[k,{name:names[k],bytes:sample[k]}]))
    if(bad)next['report.md'].bytes=btoa(atob(sample['report.md']).replace('2.7','27'))
    if(!demo)select('')
    mode(bad?'仅将 Markdown 中 East 的 2.7 改为 27。另两份文件保持原样。':'示例来自同一份多表任务，三份报告均保留真实引用。')
    set(next)
  }
  async function add(key:Key,f:File){
    show(undefined)
    if(!f.size||f.size>(key==='policy'?65536:1048576))throw new Error('文件为空或超过大小限制。')
    if(finals.includes(key)&&f.name!==key)throw new Error('请使用原始文件名 '+key)
    const bytes=new Uint8Array(await f.arrayBuffer())
    let binary=''
    for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192))
    mode('');set(prev=>({...prev,[key]:{name:f.name,bytes:btoa(binary)}}))
  }
  function card(k:Key){
    return <label className="part" key={k}><span>{label[k]}</span>
      <span className="line"><Upload size={15}/>{data[k]?.name||'选择 '+names[k]}</span>
      <input type="file" disabled={busy} aria-label={label[k]} onChange={e=>{
        const f=e.target.files?.[0];e.target.value=''
        if(f)run(async()=>{try{await add(k,f)}catch(e){set(p=>({...p,[k]:undefined}));throw e}})
      }}/></label>
  }
  const ready=inputs.every(k=>data[k])
  const payload=()=>({policy:data.policy?.bytes,orders:data.orders?.bytes,rates:data.rates?.bytes})
  return <div className="delivery">
    <div className="quick"><b>同一笔交付，三份终稿分别核验</b>
    <p>用可信原表和策略固定任务，再上传 Agent 实际交付的三份文件。每次复算数量 × 费率，核对各组总额、单位和引用行。</p>
    <div className="line wrap"><button disabled={busy} onClick={()=>load(false)}>载入正确样例</button>
      <button disabled={busy} onClick={()=>load(true)}>模拟终稿改值</button>
      <button className="link" disabled={busy} onClick={()=>{set({});mode('');show(undefined);select('')}}>清空选择</button></div>
      {demo&&<small>{demo}</small>}</div>
    <h2>1　固定原始依据</h2>
    <p>选择宿主提供的策略与两份 CSV。可先固定后交给 Agent 处理，回来时重新选择相同文件和原任务。</p>
    <div className="trio">{inputs.map(card)}</div>
    <div className="line wrap pad"><button disabled={busy||!ready} onClick={()=>run(async()=>{
      show(undefined);const pin=await api<Pin>('deliveries/bind',payload());await refresh();select(pin.id)
    })}><LockKeyhole/>固定为新任务</button>
    <label className="grow">已固定任务<select disabled={busy} value={id} onChange={e=>{select(e.target.value);show(undefined)}}>
      <option value="">选择历史任务</option>{items.map(x=><option key={x.id} value={x.id}>{x.task_sha.slice(0,12)} · {new Date(x.created*1000).toLocaleString()} · {x.checks} 次</option>)}</select></label>
    {active&&<button disabled={busy} onClick={()=>{if(confirm('删除任务摘要和验收历史？'))run(async()=>{
      await api('deliveries/'+id+'/delete',{});select('');show(undefined);await refresh()
    })}}>删除记录</button>}</div>
    {active&&<p>任务摘要　{active.task_sha}<br/>最近一次记录　{active.latest?.code||'尚未核验'}</p>}
    <h2>2　核验交付文件</h2>
    <div className="trio">{finals.map(card)}</div>
    <div className="line wrap pad"><small className="grow">策略 ≤ 64 KiB，其他每份 ≤ 1 MiB。仅检查所选文件，服务端保留摘要和判定。检查完整目录请用 CLI。</small>
      <button className="primary" disabled={busy||!active||!ready||!finals.every(k=>data[k])} onClick={()=>run(async()=>{
        show(undefined)
        const files=Object.fromEntries(finals.map(k=>[k,data[k]?.bytes]))
        show(await api<Result>('deliveries/check',{id, ...payload(),files}));await refresh()
      })}><FileCheck2/>独立复算并验收</button></div>
    {result&&<article className="pad" aria-live="polite">
      <div className="line wrap"><strong className={result.allowed?'ok':''}>{result.allowed?'核验通过':'需复核'} · {result.code}</strong>
      <button className="end" onClick={()=>download(result)}><Download/>下载验收回执</button></div>
      {result.groups!==undefined&&<p>{result.records} 条来源记录 · {result.groups} 组汇总</p>}
      {result.issues.map((s,i)=><p key={i}><mark>{s.file}</mark> {s.line?'第 '+s.line+' 行':''}{s.record?'记录 '+s.record:''} {s.field} · {s.reason}</p>)}
      <p>{result.allowed?'只适用于本次上传的字节。交付前若修改、换表或重新导出，请再次核验。':'请查看文件和对应行，检查来源、总额、格式和引用。'}</p>
      <details><summary>文件摘要与完整判定</summary><pre>{JSON.stringify(result,null,2)}</pre></details></article>}
  </div>
}
