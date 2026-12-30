'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { learnWorkflow, enrich, matchSkill, bindLocal, validateWorkflow } = require('../../src/agent/workflow');
const { resolve } = require('../../src/agent/replay');
const { Agent } = require('../../src/agent/agent');
const { SkillStore, RunStore } = require('../../src/core/store');
const { TaskManager } = require('../../src/core/tasks');

let clock = 1000;
const win = (process, app, title = 'W') => ({ process, app, title });
const XL = win('EXCEL', 'Microsoft Excel', 'Book1 - Excel');
const ev = (event, w, role, name, more = {}) => ({ event, t: (clock += 1000), win: w, el: { role, name, id: '', hosts: [], box: [0, 0, 100, 50] }, ...more });
const click = (w, role, name, more) => ev('click', w, role, name, more);
const text = (w, role, name, t) => ev('text', w, role, name, { text: t });
const key = (w, role, name, keys) => ev('key', w, role, name, { keys });

const report = () => learnWorkflow({ events: [
  click(win('explorer', 'Windows Explorer', ''), 'Button', 'Excel'),
  click(XL, 'DataItem', 'A1'), text(XL, 'DataItem', 'A1', 'ديسمبر'), key(XL, 'Edit', '', 'enter'),
  click(XL, 'DataItem', 'B5'), text(XL, 'DataItem', 'B5', '=SUM(B2:B4)'), key(XL, 'Edit', '', 'enter'),
  click(XL, 'Button', 'Bold'), key(XL, 'DataItem', 'B6', 'ctrl+s'), ev('secret', XL, 'Edit', 'Password')
] });

test('a demonstration becomes named steps, with data apart from method', () => {
  const c = report();
  assert.deepEqual(c.issues, []);
  assert.deepEqual(c.steps.map((s) => [s.action, s.target.name || s.key]), [['open', 'Microsoft Excel'], ['fill', 'A1'], ['press', 'enter'], ['fill', 'B5'], ['press', 'enter'], ['click', 'Bold'], ['press', 'B6']]);
  assert.deepEqual(c.params.map((p) => p.example), ['ديسمبر']); // the formula is part of the method
  assert.deepEqual(c.notes, ['secret_skipped']);
  assert.deepEqual(validateWorkflow(c), []);
  assert.doesNotMatch(JSON.stringify(c.steps), /"at"|"box"/, 'screen positions leaked into the method');
});

test('double clicks, repeated values and chosen names are recognised; nothing done is an issue', () => {
  const E = win('explorer', 'Windows Explorer', 'Documents');
  const c = learnWorkflow({ events: [text(E, 'Edit', 'Search', 'تقرير'), { ...click(E, 'ListItem', 'تقرير'), t: 90000 }, { ...click(E, 'ListItem', 'تقرير'), t: 90300 }] });
  assert.equal(c.steps[2].count, 2);
  assert.equal(c.steps[1].param, c.steps[2].param);
  assert.deepEqual(learnWorkflow({ events: [] }).issues, ['no_steps']);
});

test('a model may explain observed steps but not add any', () => {
  const c = enrich(report(), { name: 'التقرير الشهري', objective: 'تقرير', values: [{ steps: ['s2'], label: 'الشهر' }, { steps: ['s99'], label: 'x' }], optional: ['s6', 's77'], notes: [{ step: 's4', note: 'الجمع بمعادلة' }] });
  assert.equal(c.steps.length, 7);
  assert.deepEqual(c.params.map((p) => [p.name, p.label]), [['value1', 'الشهر']]);
  assert.deepEqual(c.steps.filter((s) => !s.required).map((s) => s.id), ['s6']);
});

test('a skill is found by other wording, and unrelated requests do not trigger it', () => {
  const s = [{ id: 'a', name: 'التقرير المالي الشهري', aliases: ['Monthly Financial Report'] }, { id: 'b', name: 'كشف الرواتب', aliases: [] }];
  for (const t of ['جهزي لي تقرير الشهر المالي بنفس طريقتي', "prepare this month's financial report using my usual method", 'سوي التقرير المالي الشهري', 'نفذي التقرير الشهري المالي حق يناير']) assert.equal(matchSkill(t, s)?.skill?.id, 'a', t);
  for (const t of ['افتح كروم', 'وش الجو اليوم', 'اكتب تقرير عن البحر', 'open excel']) assert.equal(matchSkill(t, s), null, t);
});

test('new values are read from the request', () => {
  const p = [{ name: 'value1', label: 'الشهر' }, { name: 'value2', label: 'المبلغ' }];
  assert.deepEqual(bindLocal(p, 'سوي التقرير، الشهر: يناير، المبلغ: 500'), { value1: 'يناير', value2: '500' });
  assert.deepEqual(bindLocal(p, 'سوي التقرير «فبراير» و «900»'), { value1: 'فبراير', value2: '900' });
  assert.deepEqual(bindLocal(p, 'سوي التقرير'), {});
});

test('a control is found by what it is, wherever it moved, and twins are not guessed', () => {
  const t = { role: 'Button', name: 'Save', id: null };
  const b = (id, name, x) => ({ id, role: 'Button', name, box: [x, 0, 10, 10] });
  assert.equal(resolve(t, undefined, [b(1, 'Open', 0), b(2, 'Save', 900)]).element.id, 2);
  assert.equal(resolve(t, undefined, [b(1, 'Save', 0), b(2, 'Save', 50)]).several, 2);
  assert.equal(resolve(t, undefined, [b(1, 'Save as', 0)]), null);
});

/** A small grid program: cells hold what is typed, buttons are counted. */
function grid() {
  const cells = { A1: '', B5: '' }, log = [];
  const elements = () => [...Object.keys(cells).map((n, i) => ({ id: i + 1, role: 'DataItem', name: n, value: cells[n], box: [i * 10, 0, 10, 10] })), { id: 8, role: 'Button', name: 'Bold', box: [0, 90, 10, 10] }, { id: 9, role: 'Button', name: 'Italic', box: [20, 90, 10, 10] }];
  return { cells, log, host: { async call(cmd, a) {
    if (cmd === 'observe') return { window: { window: 1, process: 'EXCEL', title: 'Book2 - Excel' }, windows: [], elements: elements(), area: [0, 0, 100, 100] };
    if (cmd === 'excel-books') return [{ window: 1, book: 'Book2', path: 'Book2', sheet: 'Sheet1', sheets: ['Sheet1'], saved: false }];
    if (cmd === 'excel-write') { cells[a.cell] = a.text; log.push(`${a.cell}=${a.text}`); }
    if (cmd === 'excel-write' || cmd === 'excel-read') { const n = a.cell || a.cells[0], c = { cell: n, kind: 'text', formula: cells[n], text: cells[n], value: cells[n], error: false }; return a.cells ? [c] : c; }
    if (cmd === 'type') { const n = Object.keys(cells)[a.element - 1]; cells[n] = a.text; log.push(`${n}=${a.text}`); }
    if (cmd === 'click') log.push(`click ${elements().find((e) => e.id === a.element).name}`);
    if (cmd === 'key') log.push(a.keys);
    return true;
  } } };
}
test('two demonstrated methods for one result stay two methods, survive a restart, and take new data', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-w-'));
  const demo = (button) => learnWorkflow({ events: [text(XL, 'DataItem', 'A1', 'ديسمبر'), key(XL, 'Edit', '', 'enter'), click(XL, 'Button', button)] });
  const first = new SkillStore(dir);
  first.saveReviewed({ name: 'تقرير عريض', candidate: demo('Bold') });
  first.saveReviewed({ name: 'تقرير مائل', candidate: demo('Italic') });

  const skills = new SkillStore(dir); // as after a restart
  assert.equal(skills.list().length, 2);
  for (const [said, button, month] of [['سوي التقرير المائل «يناير»', 'Italic', 'يناير'], ['ابغى تقرير عريض «فبراير» بنفس طريقتي', 'Bold', 'فبراير']]) {
    const g = grid();
    const engine = new Agent({ host: g.host, think: null, sight: () => 'off', findApp: null, settle: 1 });
    const tm = new TaskManager({ skills, runs: new RunStore(dir), adapters: {}, settings: () => ({ lang: 'ar' }), desktop: { plan: async () => null }, live: { engine, ready: () => 'agent_no_provider' } });
    await tm.handleText(said);
    assert.equal(tm.task.state, 'approval', said);
    assert.equal(g.log.length, 0);
    await tm.handleText('موافق');
    const end = Date.now() + 8000; while (tm.task.state !== 'verified' && Date.now() < end) await new Promise((r) => setTimeout(r, 10));
    assert.equal(tm.task.state, 'verified', JSON.stringify(tm.task.verification));
    assert.deepEqual(g.log, [`A1=${month}`, `click ${button}`]);
  }
});

test('a missing value is asked for, a correction replaces it before anything runs', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-w-')), g = grid(), skills = new SkillStore(dir);
  skills.saveReviewed({ name: 'التقرير الشهري', candidate: learnWorkflow({ events: [text(XL, 'DataItem', 'A1', 'ديسمبر')] }) });
  const tm = new TaskManager({ skills, runs: new RunStore(dir), adapters: {}, settings: () => ({ lang: 'ar' }), desktop: { plan: async () => null }, live: { engine: new Agent({ host: g.host, sight: () => 'off', settle: 1 }), ready: () => 'agent_no_provider' } });
  await tm.handleText('سوي التقرير الشهري');
  assert.equal(tm.task.state, 'clarify');
  assert.match(tm.task.message.text, /ديسمبر/);
  await tm.handleText('يناير');
  assert.equal(tm.task.plan.args.value1, 'يناير');
  const old = tm.task.plan.token;
  await tm.handleText('لا، فبراير');
  assert.equal(tm.task.plan.args.value1, 'فبراير');
  assert.equal(tm.approve(old).ok, false);
  assert.equal(g.log.length, 0);
});
