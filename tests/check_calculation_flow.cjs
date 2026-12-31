// Exercise the real request lifecycle without running expensive simulations.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, '../app/static/index.html'), 'utf8');
const de = JSON.parse(fs.readFileSync(path.join(__dirname, '../app/static/de.json'), 'utf8'));
const fields = new Map();
let invalid = false;
let finished = false;
process.on('beforeExit', () => assert.ok(finished, 'Request lifecycle check did not finish'));
const element = id => {
  if (!fields.has(id)) fields.set(id, {
    dataset: {}, hidden: id === 'results', value: '35', type: 'number',
    querySelectorAll: () => [{ type: 'number', value: invalid ? '' : '35',
      closest: () => null, checkValidity: () => !invalid }],
  });
  return fields.get(id);
};
const requests = [];
const defaults = { age: 35, retire_age: 67, mode: 'plan', nominal: true,
  gross: 85000, children: [{ age: 6 }] };
const context = {
  LANG: 'de', DE: de, MISSING: new Set(), INFO: {},
  $: element, structuredClone, AbortController, Date,
  document: { body: { classList: { toggle() {} } } },
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  navigator: { language: 'de' },
  G: [['You', 1, Object.keys(defaults).filter(k => k !== 'children').map(k => [k])]],
  setMoney: n => vm.runInContext(`P.nominal=${n}`, context),
  setLang() {}, build() {}, draw() {}, drawE() {},
  fetch: async (url, options) => {
    if (options?.method !== 'POST') return { json: async () => url === '/api/defaults'
      ? { params: defaults } : url === '/de.json' ? de : {} };
    return new Promise((resolve, reject) => requests.push({ url, options,
      resolve: data => resolve({ ok: true, json: async () => data }), reject }));
  },
};
vm.createContext(context);
const run = code => vm.runInContext(code, context);
const translation = html.slice(html.indexOf('const t='), html.indexOf('let INFO='));
const state = html.slice(html.indexOf('let P={}'), html.indexOf('function build(){'));
const handlers = html.slice(html.indexOf("$('form').onsubmit="), html.indexOf('const leadTone='));
run(translation + state + handlers);
const flush = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  const boot = html.slice(html.lastIndexOf('(async()=>{'), html.indexOf('</script></body>'));
  await run(boot);
  assert.equal(requests.length, 0, 'Opening the page must not start simulations');
  assert.equal(run('calculationState'), 'ready');
  assert.equal(run('view'), 'pot');
  assert.equal(element('compute').disabled, false);
  assert.equal(element('results').hidden, true);
  for (let i = 0; i < 10; i++) run('P.gross+=100;go()');
  assert.equal(requests.length, 0, 'Editing inputs must not send requests');

  const first = element('compute').onclick();
  assert.equal(requests.length, 1);
  assert.equal(element('compute').disabled, true);
  await element('compute').onclick();
  assert.equal(requests.length, 1, 'A second click must not duplicate a calculation');
  requests[0].resolve({ version: 1 }); await flush();
  assert.equal(requests.length, 2);
  assert.equal(run('S'), null, 'Publish both stages together');
  assert.equal(requests[0].options.body, requests[1].options.body);
  requests[1].resolve({ version: 1 }); await first;
  assert.equal(run('calculationState'), 'complete');
  assert.equal(element('results').hidden, false);
  assert.equal(run('resultParams.gross'), 86000);

  run("P.gross=90000;P.mode='annuity';P.nominal=false;go()");
  assert.equal(run('calculationState'), 'dirty');
  assert.equal(run('resultParams.gross'), 86000);
  assert.equal(run('resultParams.mode'), 'plan');
  assert.equal(run('resultParams.nominal'), true);
  assert.equal(requests.length, 2);
  const second = element('compute').onclick();
  requests[2].resolve({ version: 2 }); await flush();
  requests[3].reject(new Error('Server unavailable')); await second;
  assert.equal(run('calculationState'), 'error');
  assert.equal(run('S.version'), 1, 'A failed calculation must preserve the old complete result');
  assert.equal(run('resultParams.gross'), 86000);
  assert.equal(element('compute').disabled, false);

  const retry = element('compute').onclick();
  run('P.gross=95000;go()');
  assert.equal(requests[4].options.signal.aborted, true);
  requests[4].resolve({ version: 3 }); await retry;
  assert.equal(requests.length, 5, 'An obsolete result must not trigger exploration');
  assert.equal(run('S.version'), 1);
  assert.equal(run('calculationState'), 'dirty');

  invalid = true; run('go()');
  assert.equal(run('calculationState'), 'invalid');
  assert.equal(element('compute').disabled, true);
  await element('compute').onclick();
  assert.equal(requests.length, 5);
  invalid = false; run('go()');
  const final = element('compute').onclick();
  requests[5].resolve({ version: 4 }); await flush();
  requests[6].resolve({ version: 4 }); await final;
  assert.equal(run('resultParams.gross'), 95000);
  assert.equal(run('view'), 'inc');
  assert.equal(run('calculationState'), 'complete');
  assert.equal(requests.length, 7);
  finished = true;
})().catch(error => { console.error(error); process.exitCode = 1; });
