import fs from 'node:fs';import path from 'node:path';import zlib from 'node:zlib';import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url)),root=path.resolve(here,'../..'),out=path.join(here,'dist');fs.mkdirSync(out,{recursive:true});
for(const name of ['taskpane.html','taskpane.js','manifest-excel.xml','manifest-word.xml'])fs.copyFileSync(path.join(here,name),path.join(out,name));
for(const name of ['ui-core.js','panel.js','panel.css'])fs.copyFileSync(path.join(here,'../common',name),path.join(out,name));
fs.copyFileSync(path.join(root,'docs/oa-browser.js'),path.join(out,'oa-browser.js'));
function crc(buffer){let c=0xffffffff;for(const b of buffer){c^=b;for(let i=0;i<8;i++)c=c&1?0xedb88320^(c>>>1):c>>>1}return(c^0xffffffff)>>>0}
function chunk(type,data){const t=Buffer.from(type),size=Buffer.alloc(4),sum=Buffer.alloc(4);size.writeUInt32BE(data.length);sum.writeUInt32BE(crc(Buffer.concat([t,data])));return Buffer.concat([size,t,data,sum])}
const header=Buffer.alloc(13);header.writeUInt32BE(32,0);header.writeUInt32BE(32,4);header[8]=8;header[9]=2;const pixels=Buffer.concat(Array.from({length:32},()=>Buffer.concat([Buffer.from([0]),Buffer.from(Array.from({length:32},()=>[30,67,123]).flat())])));
fs.writeFileSync(path.join(out,'icon.png'),Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',header),chunk('IDAT',zlib.deflateSync(pixels)),chunk('IEND',Buffer.alloc(0))]));console.log('Built Office task pane and two sideload manifests:',out);
