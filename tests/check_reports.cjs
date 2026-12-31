// Test the real report/export functions against API results in both languages.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const html = fs.readFileSync(path.join(__dirname, '../app/static/index.html'), 'utf8');
const reports = fs.readFileSync(path.join(__dirname, '../app/static/reports.js'), 'utf8');
const de = JSON.parse(fs.readFileSync(path.join(__dirname, '../app/static/de.json'), 'utf8'));
for (const language of ['en', 'de']) {
 const elements = new Map(), views = [], requests = [], popups = [];
 let blocked = false, failSection = false;
 const element = id => {
  if (!elements.has(id)) elements.set(id, { id, dataset: {}, style: { width: '' }, hidden: false, clientWidth: 900,
   querySelectorAll: () => [], closest: () => element(id + '-section'),
   cloneNode() {
    if (failSection) throw Error('Report render failed');
    const text = id === 'c1-section' ? element('t1').innerHTML+element('c1').innerHTML : this.innerHTML || '';
    return { querySelectorAll: () => [], outerHTML: `<section data-source="${id}">${text}</section>` };
   },
  });
  return elements.get(id);
 };
 const context = { LANG: language, DE: de, MISSING: new Set(), INFO: {}, $: element,
  structuredClone, AbortController, Date, addEventListener() {},
  document: { documentElement: {}, addEventListener() {}, body: { classList: { toggle() {} } },
   querySelector: () => ({ textContent: ':root{color:black}' }) },
  getComputedStyle: () => ({ fontSize: '20px' }),
  localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  fetch: (...args) => { requests.push(args); throw Error('Report export must not send requests'); },
  window: { open() {
   if (blocked) return null;
   const popup = { opener: {}, closed: false, document: { open() {}, close() {}, write(text) { popup.html = text; } }, close() { this.closed = true; } };
   popups.push(popup); return popup;
  } }, q: () => '', fixture: payload, views,
 };
 vm.createContext(context);
 const run = code => vm.runInContext(code, context);
 run(reports);
 run(html.slice(html.indexOf('const t='), html.indexOf('let INFO=')));
 run(html.slice(html.indexOf('const num='), html.indexOf('// key,label,type')));
 run(html.slice(html.indexOf('const G='), html.indexOf('function build(){')));
 run(html.slice(html.indexOf("$('form').onsubmit="), html.indexOf('let rt;')));
 run('lines=(el,series,options)=>{if(el.id=="c1")views.push(view);el.innerHTML="<svg></svg>"};inputsReady=true;');
 element('results').children = [element('verdict'), element('limitations')];
 element('limitations').innerHTML = 'Limitations';
 run('calculatorVersion=fixture.version;P=structuredClone(fixture.params);resultParams=structuredClone(P);S=fixture.simulation;E=fixture.exploration;lastCompletedAt=new Date("2026-12-29T12:34:56.000Z");resultVersion=calculatorVersion;setCalculationState("complete");draw();drawE();');
 assert.equal(element('print-report').disabled, false);
 run('P.gross+=100;P.nominal=!P.nominal;go();');
 assert.equal(run('calculationState'), 'dirty');
 const before = run('JSON.stringify({P,resultParams,S,E,lastCompletedAt,view})');
 views.length = 0;
 element('report-status').textContent = 'Previous report error';
 element('print-report').onclick();
 assert.equal(popups.length, 1);
 assert.equal(element('report-status').textContent, '', 'Successful export clears errors without showing a notice');
 assert.equal(popups[0].opener, null);
 const report = popups[0].html;
 assert.ok(report.startsWith('<!doctype html>'));
 assert.ok(report.includes('<html lang="' + language + '"'));
 assert.ok(report.includes('<svg'));
 assert.ok(report.includes('@page{size:A4 portrait'));
 assert.ok(report.includes('window.print()'));
 assert.ok(report.includes('</script></body></html>'), 'Print script has a real closing tag');
 assert.ok(!report.includes('<\\/script>'));
 assert.ok(!/<(?:link|script)[^>]+(?:src|href)=/.test(report), 'Standalone report has no external assets');
 assert.ok(report.includes(language === 'de' ? 'Einstellungen im Überblick' : 'Settings summary'));
 assert.ok(report.includes(payload.version));
 assert.ok(report.includes(run('lastCompletedAt.toLocaleString(LANG=="de"?"de-DE":"en-GB")')));
 assert.equal(run('JSON.stringify({P,resultParams,S,E,lastCompletedAt,view})'), before, 'Export must preserve app inputs, results and selected view');
 const expectedViews = payload.params.mode === 'annuity' ? ['pot','cash','inc'] : ['pot','exit','cash','inc','total'];
 assert.deepEqual(views.slice(0,-1), expectedViews);
 assert.equal(views.at(-1), 'pot', 'The selected app chart is restored');
 assert.ok(report.includes(payload.params.nominal ? (language === 'de' ? 'Euro-Beträge nominal' : 'Plain euros (nominal)') : (language === 'de' ? 'Heutige Kaufkraft' : "Today&#39;s purchasing power")));
 const summary = run('ReportDocument.settings(resultParams,G,t,num)');
 const gross = run('num(resultParams.gross)');
 assert.ok(summary.includes(gross));
 assert.ok(!summary.includes(run('num(P.gross)')), 'Summary must use the calculated salary');
 assert.ok(summary.includes(language === 'de' ? 'Art des Nebenverdienstes' : 'Side job is'));
 assert.ok(summary.includes(language === 'de' ? 'Hälftige Besteuerung' : 'Half-taxation'));
 const originalGig = payload.params.gig;
 run('resultParams.gig=0');
 assert.ok(!run('ReportDocument.settings(resultParams,G,t,num)').includes(language === 'de' ? 'Art des Nebenverdienstes' : 'Side job is'));
 run(`resultParams.gig=${originalGig}`);
 // Escaping applies to report metadata and settings, even if unexpected text arrives.
 run('resultParams.gross="<img src=x onerror=alert(1)>"');
 const escaped = run('ReportDocument.settings(resultParams,G,t,num)');
 assert.ok(!escaped.includes('<img'));
 run('resultParams.gross=fixture.params.gross');
 blocked = true;
 element('print-report').onclick();
 assert.ok(element('report-status').textContent.includes(language === 'de' ? 'Pop-ups' : 'pop-ups'));
 blocked = false; failSection = true;
 element('print-report').onclick();
 assert.equal(popups.at(-1).closed, true);
 assert.equal(run('JSON.stringify({P,resultParams,S,E,lastCompletedAt,view})'), before, 'Failed export must restore chart state too');
 assert.equal(requests.length, 0);
 assert.equal(run('MISSING.size'), 0, `Missing translations: ${run('[...MISSING].join("; ")')}`);
}
