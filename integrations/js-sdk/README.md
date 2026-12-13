# OmniAgent JavaScript / TypeScript SDK

Build with `npm install --ignore-scripts && npm run build`, test with `npm test`, package with `npm pack`. No runtime npm dependencies. The build copies the audited single-file browser core from `docs/oa-browser.js`.

```js
import {auditTables, EvidenceClient} from '@omniagent/evidence';
const result=await auditTables({source:'id,version,value\nA,v1,91\nA,v2,91\n',claims:'id,version,value,ref\nA,v1,91,R2\n',keys:[['id','id'],['version','version']],value:['value','value'],citation:'ref'});
console.log(result.allowed,result.rows[0].code); // false, CITATION_KEY_MISMATCH
// REST uses the host's immutable startup policy; always check allowed before output.
const client=new EvidenceClient('http://127.0.0.1:8787');
```

Browser: `<script src="oa-browser.js"></script>` exposes `window.OmniAgent.parseCSV` (synchronous) and `auditTables` (async for SHA256). No upload, model, fetch or local service is used by local checks. Only selected structured CSV/TSV fields are checked. Default coverage is submitted rows, explicitly reported in `coverage`; use `requireCompleteCoverage:true` to require every source identity group. This basic local checker is not the multi-file Python Gate or natural-language verification.
