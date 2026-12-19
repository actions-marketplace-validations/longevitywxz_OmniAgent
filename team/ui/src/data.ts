export type Session = {username:string; csrf:string}
export type Submission = {
  title:string
  source:string
  claims:string
  keys:string[]
  value:string
  unit:string | null
  citation:string | null
}
export type Job = {
  id:string
  title:string
  status:'queued'|'running'|'done'|'failed'|'cancelled'
  cached:boolean
  created:number
  trace:{step:string; ms:number}[]
  error?:string
  input:Submission
  result?:{
    allowed:boolean
    passed:number
    total:number
    rows:{status:string; code:string; reason:string; source:number|null; suggestion:number|null}[]
  }
}
export type Stats = {hits:number; misses:number; queued:number; running:number; done:number; avg_ms:number}
export type Document = {id:string; title:string}
type Hit=Document&{start:number;end:number;text:string;score:number}
export type Answer = {answer:string; hits:Hit[];related?:Hit[];retrieval?:{mode:string;reason:string;indexed:number;reused:number}}
export type Item = {name:string; description:string; uri?:string; preview:unknown}
export type Catalog = {tools:Item[]; resources:Item[]; prompts:Item[]}

export const samples:Submission[] = [
  {
    title:"销售周报", keys:["门店","周次"], value:"销售额", unit:"单位", citation:"引用",
    source:`门店,周次,销售额,单位
徐汇,第1周,76,万元
徐汇,第2周,92,万元
静安,第2周,68,万元`,
    claims:`门店,周次,销售额,单位,引用
徐汇,第2周,92,万元,2
静安,第2周,86,万元,3`
  },
  {
    title:"模型实验", keys:["模型","版本","种子"], value:"准确率",unit:"单位",citation:"引用",
    source:`模型,版本,种子,准确率,单位
Atlas,v1,42,91,%
Atlas,v2,42,91,%
Atlas,v2,75,93,%`,
    claims:`模型,版本,种子,准确率,单位,引用
Atlas,v2,42,91,%,1
Atlas,v2,75,93,%,3`
  },
  {
    title:"运营月报", keys:["渠道","月份"],value:"访问量",unit:"单位",citation:"引用",
    source:`渠道,月份,访问量,单位
站内,2026-03,1800,次
站外,2026-03,2400,次`,
    claims:`渠道,月份,访问量,单位,引用
站内,2026-03,1800,次,1
站外,2026-03,2400,万次,2`
  },
  {
    title:"物流时效", keys:["路线","批次"],value:"实际用时",unit:"单位",citation:"引用",
    source:"路线,批次,实际用时,单位\n苏州至上海,A,120,分钟\n苏州至上海,B,90,分钟",
    claims:"路线,批次,实际用时,单位,引用\n苏州至上海,A,120,分钟,1\n苏州至上海,B,90,分钟,1"
  },
  {
    title:"质量抽检", keys:["产品","批号"],value:"合格率",unit:"单位",citation:"引用",
    source:"产品,批号,合格率,单位\n连接器,K5,97.3,%\n连接器,K6,96.8,%",
    claims:"产品,批号,合格率,单位,引用\n连接器,K5,97.3,%,1\n连接器,K6,96.8,%,"
  }
]
export const empty:Submission = {title:"",source:"",claims:"",keys:[],value:"",unit:null,citation:null}

export class Expired extends Error {}
export async function request<T>(path:string, csrf?:string, body?:unknown): Promise<T> {
  const response = await fetch("/api/"+path, {
    credentials:"same-origin",
    referrerPolicy:"same-origin",
    cache:"no-store",
    method:body === undefined ? "GET" : "POST",
    headers:{...(csrf && {"X-CSRF":csrf}),...(body!==undefined && {"Content-Type":"application/json"})},
    body:JSON.stringify(body)
  })
  if ((response.status===401 || response.status===403) && path!=="login") throw new Expired("会话已结束，请重新登录。")
  const data = await response.json().catch(()=>null)
  if (!response.ok) throw new Error(typeof data?.detail==="string"?data.detail:"请求未完成，请确认输入格式和大小。")
  return data
}
