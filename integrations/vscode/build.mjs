import fs from 'node:fs';import path from 'node:path';import {fileURLToPath} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url));fs.copyFileSync(path.resolve(here,'../../docs/oa-browser.js'),path.join(here,'oa-browser.cjs'));fs.copyFileSync(path.resolve(here,'../common/ui-core.js'),path.join(here,'ui-core.cjs'));console.log('Built local VS Code extension assets.');
