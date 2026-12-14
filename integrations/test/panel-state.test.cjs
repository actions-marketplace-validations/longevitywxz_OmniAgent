'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function panel(host) {
  let downloads = 0;
  const nodes = {};
  function get(id) {
    return nodes[id] ||= {
      value: '', checked: false, textContent: '',
      addEventListener(type, listener) { this[type] = listener; }
    };
  }
  const context = {
    document: { getElementById: get, createElement: () => ({ click() { downloads++; } }) },
    Blob, URL: { createObjectURL() { return 'blob:demo'; } }, setTimeout() {},
    OAIntegration: { table: csv => ({csv, scope: 'full'}) },
    OmniAgent: { auditTables: async () => ({allowed: true, code: 'MATCH', rows: []}) },
    chrome: { tabs: { query: async () => [{id: 10}] }, scripting: { executeScript: async () => [] } }
  };
  vm.createContext(context);
  function load(file) {
    vm.runInContext(fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8'), context);
  }
  load('common/panel.js');
  load(host === 'office' ? 'office/taskpane.js' : 'browser-extension/popup.js');
  get('keys').value = '[["id","id"]]';
  get('value').value = '["score","score"]';
  get('unit').value = 'null';
  get('source').value = get('claims').value = 'id,score\nA,91';
  function assertExpired() {
    assert.equal(context.OAPanel.last(), null);
    assert.equal(get('result').textContent, '');
    get('download').click();
    assert.equal(downloads, 0);
    assert.match(get('status').textContent, /Verify current inputs first/);
  }
  return {get, context, assertExpired};
}

test('empty selection followed by tab read failure cannot export the last pass', async () => {
  const {get, context, assertExpired} = panel();
  await get('verify').click();
  assert.ok(context.OAPanel.last().result.allowed);
  await get('capture').click();
  assert.match(get('status').textContent, /Select a structured/);
  assertExpired();
  assert.equal(get('claims').value, '');
  context.chrome.tabs.query = async () => { throw Error('tab changed'); };
  await get('capture').click();
  assert.match(get('status').textContent, /tab changed/);
  assertExpired();
});

test('late capture cannot undo a subsequent failed read', async () => {
  const {get, context, assertExpired} = panel();
  let resolve;
  context.chrome.tabs.query = () => new Promise(done => { resolve=done; });
  context.chrome.scripting.executeScript = async () => [{result:'older report'}];
  await get('verify').click();
  const first = get('capture').click();
  assert.equal(context.OAPanel.last(), null);
  context.chrome.tabs.query = async () => [];
  await get('capture').click();
  resolve([{id:42}]);
  await first;
  assert.equal(get('claims').value, '');
  assertExpired();
});

test('an audit in flight cannot reauthorize after capture fails', async () => {
  const {get, context, assertExpired} = panel();
  let resolve;
  context.OmniAgent.auditTables = () => new Promise(done => { resolve=done; });
  const prior = get('verify').click();
  await get('capture').click();
  resolve({allowed:true, code:'MATCH'});
  await prior;
  assertExpired();
});

test('Office host failure clears displayed and downloadable results', async () => {
  const {get, context, assertExpired} = panel('office');
  await get('verify').click();
  assert.ok(context.OAPanel.last().result.allowed);
  await get('capture-claims').click();
  assert.match(get('status').textContent, /Excel or Word/);
  assertExpired();
});
