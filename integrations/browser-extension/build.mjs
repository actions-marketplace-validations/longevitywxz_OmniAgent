import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'../..'),output=path.join(here,'dist');fs.mkdirSync(output,{recursive:true});
for(const name of ['manifest.json','popup.html','popup.js'])fs.copyFileSync(path.join(here,name),path.join(output,name));
for(const name of ['ui-core.js','panel.js','panel.css'])fs.copyFileSync(path.join(here,'../common',name),path.join(output,name));
fs.copyFileSync(path.join(root,'docs/oa-browser.js'),path.join(output,'oa-browser.js'));console.log('Built MV3 extension:',output);
