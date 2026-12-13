import local from './local.cjs';
export type RecordRow=Record<string,string>;
export type Column=string|number;
export type Mapping=[Column,Column];
export interface ParsedTable {columns:string[];rows:string[][];lines?:number[]}
export interface AuditOptions {source:string|ParsedTable;claims:string|ParsedTable;keys:Mapping[];value:Mapping;unit?:Mapping|null;citation?:Column|null;requireCompleteCoverage?:boolean}
export interface AuditRow {index:number;status:'COMPLETE'|'INCOMPLETE'|'CONFLICT'|'OUTPUT_MISMATCH';code:string;reason:string;source:number|null;suggestion:number|null;line:number;citations:number[]}
export interface AuditResult {version:string;scope:'local-csv-basic';allowed:boolean;code:string;rows:AuditRow[];evidence:Record<string,unknown>;source_sha:string;claims_sha:string;source_columns:string[];claim_columns:string[];coverage:{mode:string;issues:unknown[];unchecked_source_groups:number};summary:{total:number;passed:number;rejected:number}}
export interface Verification {allowed:boolean;code:string;reason?:string;output:RecordRow[]|null;report_sha:string|null;source_sha:string;audit:unknown}
export interface JobResult<T>{job_id:string;report_id:string;result:T}
export async function auditTables(options:AuditOptions):Promise<AuditResult>{return local.auditTables(options)}
export function parseCSV(text:string,delimiter=','):ParsedTable{return local.parseCSV(text,delimiter)}
export class EvidenceClient{
 readonly baseURL:string;
 constructor(baseURL='http://127.0.0.1:8787',private timeoutMs=30000){const url=new URL(baseURL);if(!['http:','https:'].includes(url.protocol))throw new Error('Use an HTTP(S) evidence endpoint.');this.baseURL=url.href.replace(/\/$/,'');if(!Number.isFinite(timeoutMs)||timeoutMs<=0)throw new Error('timeoutMs must be positive.')}
 private async request(path:string,body?:unknown):Promise<any>{const response=await fetch(this.baseURL+path,{method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),signal:AbortSignal.timeout(this.timeoutMs)});const data=await response.json();if(!response.ok)throw new Error(data.reason||data.error||'Evidence request failed.');return data}
 submitReport(records:RecordRow[]):Promise<JobResult<Verification>>{return this.request('/v1/verify/report',{records})}
 async verifyReport(records:RecordRow[]):Promise<Verification>{return (await this.submitReport(records)).result}
 async verifyClaim(request:unknown):Promise<unknown>{return (await this.request('/v1/verify/claim',request)).result}
 async compareTables(request:unknown):Promise<unknown>{return (await this.request('/v1/verify/table',request)).result}
 async findEvidence(request:unknown):Promise<unknown>{return (await this.request('/v1/evidence/search',request)).result}
 getJob(id:string):Promise<unknown>{return this.request('/v1/jobs/'+encodeURIComponent(id))}
 getReport(id:string):Promise<unknown>{return this.request('/v1/reports/'+encodeURIComponent(id))}
}
