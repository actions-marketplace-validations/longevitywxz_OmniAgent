import https from 'node:https';import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
const args=process.argv.slice(2),get=name=>args[args.indexOf(name)+1];
if(!args.includes('--cert')||!args.includes('--key'))throw Error('Usage: node serve.mjs --cert YOUR_CERT.pem --key YOUR_KEY.pem. No certificates are generated or installed.');
const root=path.join(path.dirname(fileURLToPath(import.meta.url)),'dist');
const types={'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png','.xml':'application/xml'};
https.createServer({cert:fs.readFileSync(get('--cert')),key:fs.readFileSync(get('--key'))},(request,response)=>{
 const name=decodeURIComponent(new URL(request.url,'https://localhost').pathname),target=path.resolve(root,'.'+name);
 if(!target.startsWith(root+path.sep)||!fs.existsSync(target)||!fs.statSync(target).isFile()){response.writeHead(404);response.end();return}
 response.writeHead(200,{'Content-Type':types[path.extname(target)]||'application/octet-stream','Cache-Control':'no-store'});fs.createReadStream(target).pipe(response)
}).listen(9443,'127.0.0.1',()=>console.log('Office task pane: https://localhost:9443/taskpane.html'));
