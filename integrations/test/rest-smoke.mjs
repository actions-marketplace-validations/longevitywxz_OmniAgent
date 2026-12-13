import {spawn} from 'node:child_process';
import readline from 'node:readline';
import assert from 'node:assert/strict';
import {EvidenceClient} from '../js-sdk/dist/index.js';
const python=process.argv[2]||'python',child=spawn(python,['-B','-m','omniagent.bridge_rest','--config','connectors/host-policy.json','--port','0'],{stdio:['ignore','pipe','pipe']});
let errors='',timer;child.stderr.on('data',chunk=>errors+=chunk);
try{
 const ready=new Promise((resolve,reject)=>{const lines=readline.createInterface({input:child.stdout});lines.on('line',line=>{const match=line.match(/http:\/\/127\.0\.0\.1:(\d+)/);if(match)resolve('http://127.0.0.1:'+match[1])});child.once('exit',code=>reject(Error('REST exited '+code+' '+errors)))});
 const url=await Promise.race([ready,new Promise((_,reject)=>timer=setTimeout(()=>reject(Error('REST startup timeout')),10000))]);clearTimeout(timer);
 const client=new EvidenceClient(url),records=[{model:'Model A',version:'v1',accuracy:'91',ref:'1'}];
 const job=await client.submitReport(records);assert.equal(job.result.allowed,true);assert.equal((await client.getJob(job.job_id)).status,'completed');assert.equal((await client.getReport(job.report_id)).allowed,true);
 assert.equal((await client.verifyReport([{...records[0],ref:'2'}])).allowed,false);
 console.log(JSON.stringify({sdk:'typed-node-client',server:'real-python-rest',good:true,bad:false,job:'completed',report:'retrieved'}));
}finally{clearTimeout(timer);child.kill()}
