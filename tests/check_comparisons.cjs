// Exercise the actual embedded renderer against a server response.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const { params, result } = JSON.parse(fs.readFileSync(0, 'utf8'));
const html = fs.readFileSync(path.join(__dirname, '../app/static/index.html'), 'utf8');
const de = JSON.parse(fs.readFileSync(path.join(__dirname, '../app/static/de.json'), 'utf8'));
const translation = html.slice(html.indexOf('const t='), html.indexOf('let INFO='));
const money = html.slice(html.indexOf('const num='), html.indexOf('// key,label,type'));
const renderer = html.slice(html.indexOf('const leadTone='), html.indexOf('const V='));
const strip = text => text.replace(/<[^>]*>/g, '');
const euros = text => Number(strip(text).replace(/−/g, '-').replace(/[^\d-]/g, ''));
const percent = text => Number(strip(text).replace(/−/g, '-').replace(',', '.').replace(/[^\d.\-]/g, ''));
const round1 = value => Number(value.toFixed(1));
for (const language of ['en', 'de']) {
  const fields = Object.fromEntries(['verdict', 'sub', 'tiles', 'atret'].map(id => [id, {}]));
  // Unsaved edits must never relabel or reinterpret the last completed result.
  const context = { P: { ...params, age: params.age + 7, retire_age: 70,
    nominal: !params.nominal, mode: params.mode === 'annuity' ? 'plan' : 'annuity' },
    resultParams: params, S: result, E: null, LANG: language, DE: de,
    MISSING: new Set(), $: id => fields[id], q: () => '' };
  vm.createContext(context);
  vm.runInContext(translation + money + renderer + ';head();atRet();', context);
  const k = result.horizon - params.age;
  const kr = params.retire_age - params.age;
  const rows = [...fields.atret.innerHTML.matchAll(/<tr[^>]*>(.*?)<\/tr>/gs)].map(match => match[1]);
  const row = label => {
    const translated = language === 'de' ? de[label] : label;
    const found = rows.find(value => strip(value).startsWith(translated.replace('{a}', params.retire_age)));
    assert.ok(found, `Missing row: ${label}`);
    return [...found.matchAll(/<td[^>]*>(.*?)<\/td>/gs)].map(match => match[1]);
  };
  const checkLead = (cells, expected) => {
    assert.equal(euros(cells.at(-2)), Math.round(expected.diff));
    assert.equal(percent(cells.at(-1)), round1(expected.rel));
  };
  const at = (name, index, divisor = 1) => ({
    diff: result.comparisons[name].diff[1][index] / divisor,
    rel: result.comparisons[name].rel[1][index],
  });
  if (params.mode === 'break') {
    checkLead(row('Hypothetical payout at age {a}'), at('liquidation', kr));
  } else {
    checkLead(row('Paid out in total'), at('cash', k));
    checkLead(row('Average per month'), at('cash', k, (result.horizon - params.retire_age) * 12));
    if (Math.abs(result.series.pkg_exit[1][k]) + result.series.etf_exit[1][k] > 1)
      checkLead(row('Hypothetical remaining value, after tax'), at('liquidation', k));
  }
  const balance = row('Depot value, before tax');
  assert.equal(euros(balance[params.invest_refund ? 3 : 1]), Math.round(result.series.pkg_pot[1][kr]));
  assert.equal(percent(balance.at(-1)), round1(at('balance', kr).rel));
  if (Math.abs(result.head.rel) >= .02) {
    const expected = vm.runInContext(`hundred(${Math.abs(result.head.diff)})`, context);
    assert.ok(fields.verdict.textContent.includes(expected));
  }
  const cancellation = vm.runInContext(`sgn(${at('liquidation', kr).diff})`, context);
  assert.ok(fields.tiles.innerHTML.includes(cancellation));
  if (params.mode === 'plan') {
    const label = language === 'de' ? de['<b>After tax (Step 2):</b> The median lead across simulations is {p2}.'].split('{p2}')[0]
      : '<b>After tax (Step 2):</b> The median lead across simulations is ';
    const summary = fields.atret.innerHTML.slice(fields.atret.innerHTML.indexOf(label));
    assert.ok(summary.startsWith(label));
    const figure = summary.match(/<span[^>]*>([^<]*)<\/span>/)[1];
    assert.equal(percent(figure), round1(result.comparisons.total.rel[1][k]));
  }
  const plots = [];
  context.$ = id => fields[id] ||= { querySelectorAll: () => [] };
  context.view = 'pot';
  context.unit2 = 'eur';
  context.lines = (element, series, options) => plots.push({ element, series, options });
  const views = html.slice(html.indexOf('const V='), html.indexOf('const nice='));
  const draw = html.slice(html.indexOf('function draw(){'), html.indexOf('function drawE(){'));
  vm.runInContext(views + draw, context);
  const tabs = params.mode === 'annuity' ? ['pot', 'cash', 'inc'] : ['pot', 'exit', 'cash', 'inc', 'total'];
  for (const tab of tabs) {
    context.view = tab; plots.length = 0;
    vm.runInContext('draw();', context);
    const taxLabel = tab === 'pot' ? 'before tax' : 'after tax';
    assert.ok(!/<strong>|<b>/.test(fields.t1.innerHTML), 'Title uses one consistent weight');
    assert.ok(fields.d1.innerHTML.includes(`<strong>${language === 'de' ? de[taxLabel] : taxLabel}</strong>`));
    assert.ok(fields.d1.innerHTML.startsWith('<li>'), 'Keep the description as bullet points');
    assert.ok(!/<br\b/i.test(fields.d1.innerHTML), 'Each bullet wraps naturally');
    assert.deepEqual([...fields.tabs.innerHTML.matchAll(/data-v="([^"]+)"/g)].map(match => match[1]), tabs);
    const startAge = tab === 'cash' ? 55 : tab === 'inc' ? params.retire_age - 5 : params.age;
    assert.equal(plots[0].options.from, Math.max(startAge - params.age, 0));
    assert.ok(plots[0].options.aria.includes(language === 'de' ? de[taxLabel] : taxLabel));
    if (tab === 'pot' && params.mode !== 'plan') {
      assert.ok(!fields.d1.innerHTML.includes(language === 'de' ? 'Auszahlungsplan' : 'payout plan'));
    }
    if (tab === 'inc' && params.mode === 'break') {
      assert.ok(fields.d1.innerHTML.includes(language === 'de' ? 'Einmalige' : 'One-off'));
    }
  }
  if (params.mode === 'annuity') {
    context.view = 'total'; plots.length = 0;
    vm.runInContext('draw();', context);
    assert.equal(context.view, 'inc');
    assert.ok(!fields.tabs.innerHTML.includes('data-v="total"'));
    assert.ok(!fields.tabs.innerHTML.includes('data-v="exit"'));
    assert.equal(fields['annuity-note'].hidden, false);
    assert.equal(fields['lead-valuation-notes'].hidden, true);
    assert.equal(fields['lead-annuity-note'].hidden, false);
    assert.equal(plots[0].options.from, Math.max(kr - 5, 0));
    assert.equal(plots[1].options.from, kr);
    assert.deepEqual(plots[1].series[0].d, result.comparisons.cash.diff);
    const ageRow = [...fields.tbl.innerHTML.matchAll(/<tr[^>]*>(.*?)<\/tr>/gs)]
      .map(match => match[1]).find(value => value.startsWith(`<th scope="row">${result.horizon}<`));
    assert.ok(ageRow, 'Annuity comparison age must be present in the age table');
    const cells = [...ageRow.matchAll(/<td[^>]*>(.*?)<\/td>/gs)].map(match => match[1]);
    assert.equal(euros(cells[2]), Math.round(result.series.av_cash[1][k]));
    assert.equal(euros(cells[5]), Math.round(result.series.etf_cash[1][k]));
    assert.equal(euros(cells[6]), Math.round(result.comparisons.cash.diff[1][k]));
  }
}
