const test=require('node:test'),assert=require('node:assert/strict'),{OmniAgent}=require('../dist/nodes/OmniAgent/OmniAgent.node.js');
test('actual SDK node returns only verified output and blocks rejected reports',async()=>{const node=new OmniAgent(),records=[{id:'A',value:'1',ref:'1'}];
 const context={getInputData:()=>[{json:{}}],getNodeParameter:name=>name==='baseUrl'?'http://127.0.0.1:8787':records,getNode:()=>({name:'OmniAgent',type:'omniAgent',typeVersion:1,parameters:{},position:[0,0],id:'test'}),continueOnFail:()=>false,helpers:{httpRequest:async()=>({result:{allowed:true,output:records,code:'MATCH'}})}};
 assert.equal((await node.execute.call(context))[0][0].json.allowed,true);
 context.helpers.httpRequest=async()=>({result:{allowed:false,output:null,code:'CITATION_KEY_MISMATCH'}});
 await assert.rejects(()=>node.execute.call(context),/CITATION_KEY_MISMATCH/);
});
