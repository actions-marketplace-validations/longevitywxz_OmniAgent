import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';import {spawnSync} from 'node:child_process';
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'..'),tool=path.resolve(process.argv[2]||path.join(here,'node_modules')),work=path.resolve(process.argv[3]||path.join(here,'.build'));
const tsc=path.join(tool,'typescript/bin/tsc');if(!fs.existsSync(tsc))throw Error('Install the optional toolchain in an isolated directory first.');fs.mkdirSync(work,{recursive:true});
function node(args,env={}){const result=spawnSync(process.execPath,args,{cwd:root,stdio:'inherit',env:{...process.env,...env}});if(result.status!==0)process.exit(result.status||1)}
for(const project of ['js-sdk','browser-extension','office','vscode'])node([path.join(here,project,'build.mjs')],{OMNI_TSC:tsc});
const pkg=JSON.parse(fs.readFileSync(path.join(tool,'n8n-workflow/package.json')));
const n8n={compilerOptions:{target:'ES2022',module:'Node16',moduleResolution:'Node16',strict:true,declaration:true,rootDir:path.join(here,'n8n'),outDir:path.join(here,'n8n/dist'),skipLibCheck:true,lib:['ES2022','DOM'],types:['node'],typeRoots:[path.join(tool,'@types')],paths:{'n8n-workflow':[path.resolve(tool,'n8n-workflow',pkg.types)]}},include:[path.join(here,'n8n/nodes/**/*.ts').replace(/\\/g,'/')]};
const config=path.join(work,'n8n.json');fs.writeFileSync(config,JSON.stringify(n8n,null,2));node([tsc,'-p',config]);
for(const [name,files,types] of [['office',['office/taskpane.js','office/globals.d.ts'],['office-js']],['vscode',['vscode/extension.cjs'],['node','vscode']]]){
 const config=path.join(work,name+'.json');fs.writeFileSync(config,JSON.stringify({compilerOptions:{target:'ES2022',module:'Node16',moduleResolution:'Node16',allowJs:true,checkJs:true,noEmit:true,strict:false,skipLibCheck:true,lib:['ES2022','DOM'],typeRoots:[path.join(tool,'@types')],types,paths:{vscode:[path.join(tool,'@types/vscode/index.d.ts')]}},files:files.map(f=>path.join(here,f))},null,2));node([tsc,'-p',config]);
}
for(const project of ['js-sdk','n8n','vscode'])fs.copyFileSync(path.join(root,'LICENSE'),path.join(here,project,'LICENSE'));
for(const project of ['office','browser-extension'])fs.copyFileSync(path.join(root,'LICENSE'),path.join(here,project,'dist/LICENSE'));
console.log('All ecosystem components built; Office/VS Code checked against actual API declarations.');
