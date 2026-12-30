'use strict';
// Excel cells in taught methods. Each case comes from a failure seen in real Excel; the live
// proof is tests/e2e/excel-skill.js, because a stand-in cannot show how Excel itself behaves.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { learnWorkflow, enrich, matchSkill, bindLocal, validateWorkflow } = require('../../src/agent/workflow');
const { withoutPlace, destination, shiftOf, amount, entry, holds, references } = require('../../src/agent/sheet');
const { Agent, createSession } = require('../../src/agent/agent');
const { SkillStore, RunStore } = require('../../src/core/store');
const { TaskManager } = require('../../src/core/tasks');

const win = { process: 'EXCEL', app: 'Microsoft Excel', title: 'Plan.xlsx - Excel' };
const place = { book: 'Plan.xlsx', path: 'C:\\w\\Plan.xlsx', sheet: 'January' };
const cell = (t, name, formula, kind, more = {}) => ({ event: 'cell', t, win, place, cause: 'hand', many: 0, cells: [{ cell: name, kind, formula, before: '', header: '', r1c1: kind === 'formula' ? '=RC[-1]*2' : undefined, ...more }] });
const select = (t, name) => ({ event: 'select', t, win, place, cell: name });
const grid = (event, t, more) => ({ event, t, win, grid: true, el: { role: 'DataItem', name: '' }, ...more });
const lesson = () => [
  select(1, 'D4'), grid('click', 2), cell(9, 'D4', 'December', 'text'), grid('key', 10, { keys: 'enter' }),
  grid('click', 20), select(21, 'E4'), grid('key', 28, { keys: 'ctrl+v' }), cell(27, 'E4', '700', 'number'), grid('key', 30, { keys: 'enter' }),
  cell(49, 'F4', '=E4*2', 'formula'), grid('key', 50, { keys: 'enter' }), { ...grid('key', 60, { keys: 'ctrl+s' }) },
  { event: 'key', t: 70, win, keys: 'ctrl+shift+space', el: null }
];
const learn = (events) => learnWorkflow({ events });
const flat = (c) => c.steps.map((s) => (s.action === 'press' ? s.key : `${s.action} ${s.target.name}${s.example !== undefined ? ` ${s.example}` : ''}`));

test('typed, pasted and formula entries belong to the cell that holds them', () => {
  const c = learn(lesson());
  assert.deepEqual(flat(c).slice(1), ['fill D4 December', 'fill E4 700', 'fill F4 =E4*2', 'ctrl+s']);
  assert.deepEqual(c.params.map((p) => p.example), ['December', '700']);
  const f = c.steps.find((s) => s.target.name === 'F4');
  assert.equal(f.param, undefined);
  assert.deepEqual([f.cell.kind, f.cell.formula, f.cell.refs, f.cell.sheet, f.cell.path], ['formula', '=E4*2', ['E4'], 'January', place.path]);
  assert.deepEqual(validateWorkflow(c), []);
});
test('a model cannot turn a formula into a value', () => {
  const c = learn(lesson()), f = c.steps.find((s) => s.target.name === 'F4');
  assert.equal(enrich(c, { values: [{ steps: [f.id], label: 'x' }] }).params.length, 0);
});
test('corrections, undone entries and Bold on a selection are learned as they ended', () => {
  const c = learn([cell(5, 'A2', 'Tee', 'text'), cell(9, 'A2', 'Tea', 'text', { before: 'Tee' }), cell(12, 'B2', '5', 'number'), cell(15, 'B2', '', 'empty', { before: '5' }), select(20, 'A1:C1'), grid('key', 21, { keys: 'ctrl+b' })]);
  assert.deepEqual(flat(c), ['open Microsoft Excel', 'fill A2 Tea', 'click A1:C1', 'ctrl+b']);
});
test('a ribbon paste becomes the entry, another ribbon command stays a command', () => {
  const ribbon = (t, name) => ({ event: 'click', t, win, el: { role: 'Button', name, id: '', hosts: [] }, button: 'left' });
  assert.deepEqual(flat(learn([select(1, 'B2'), ribbon(2, 'Paste'), { ...cell(3, 'B2', '700', 'number'), cause: 'command' }])).slice(-1), ['fill B2 700']);
  assert.deepEqual(flat(learn([select(1, 'B2'), ribbon(2, 'Sort A to Z'), { ...cell(3, 'B2', '700', 'number'), cause: 'command' }])).slice(-2), ['click B2', 'click Sort A to Z']);
});
test('an edit that could not be read is reported', () => {
  assert.deepEqual(learn([...lesson(), { event: 'unread', t: 99, win }]).notes, ['cells_unread']);
});

const book = (window, p, sheets = ['January']) => ({ window, book: path.win32.basename(p), path: p, sheet: sheets[0], sheets });
const step = { action: 'fill', target: { role: 'DataItem', name: 'D4', app: 'EXCEL' }, cell: { ...place, kind: 'text' } };
test('only the taught workbook is used, whichever window is in front', () => {
  const here = book(2, place.path), other = book(1, 'C:\\w\\Other.xlsx');
  assert.equal(destination(step, [other, here]).window, 2);
  assert.equal(destination(step, [other]), null);
  assert.throws(() => destination(step, [book(1, 'D:\\a\\Plan.xlsx'), book(2, 'D:\\b\\Plan.xlsx')]), { code: 'workbook_ambiguous' });
  assert.throws(() => destination(step, [book(1, place.path, ['March', 'May'])]), { code: 'worksheet_not_found' });
  assert.equal(destination(step, [other, here], 'نفذها على ملف Other').window, 1); // the user named it
  const two = book(2, place.path, ['January', 'December']);
  assert.equal(destination(step, [two], 'بالقيم "December" و "950"').sheet, 'January'); // a value, not a sheet
  assert.equal(destination(step, [two], 'نفذها في ورقة December').sheet, 'December');
});
test('a skill saved before cells were recorded still finds its workbook', () => {
  const old = { action: 'fill', target: { role: 'DataItem', name: 'D4', app: 'EXCEL', window: 'My Plan - v2.xlsx - Excel', hosts: ['Grid', 'Sheet January', 'My Plan - v2'] } };
  assert.deepEqual(destination(old, [book(1, 'C:\\Other.xlsx'), book(7, 'C:\\My Plan - v2.xlsx', ['Notes', 'January'])]), { window: 7, path: 'C:\\My Plan - v2.xlsx', book: 'My Plan - v2.xlsx', sheet: 'January', adapted: false });
});
test('another row, amounts and read-back', () => {
  const steps = ['D4', 'E4', 'F4'].map((name) => ({ ...step, target: { ...step.target, name } }));
  assert.equal(shiftOf(steps, 'نفذها في الصف ٩'), 5);
  assert.equal(shiftOf(steps, 'بالقيم January و 950'), 0);
  assert.equal(shiftOf([...steps, { ...step, target: { ...step.target, name: 'D5' } }], 'row 9'), 0);
  assert.deepEqual(['٩٥٠', '1,250.5', '950 ريال', 'January', '12 / 5'].map(amount), ['950', '1250.5', '950', null, null]);
  assert.deepEqual(entry({ param: 'v', example: '700' }, '٩٥٠'), { text: '950', kind: 'number' });
  assert.equal(holds({ kind: 'formula', formula: '=E4*2', value: 1900 }, { kind: 'formula', text: '=e4 * 2' }), true);
  assert.equal(holds({ kind: 'number', formula: '1900', value: 1900 }, { kind: 'formula', text: '=E4*2' }), false);
  assert.equal(holds({ kind: 'formula', formula: '=E4*2', error: true, value: '#VALUE!' }, { kind: 'formula', text: '=E4*2' }), false);
  assert.deepEqual(references(`=SUM($B$2:B4)*Rates!C1+IF(A1="Z9",LOG10(2),0)`), ['$B$2:B4', 'Rates!C1', 'A1']);
});
test('words that say where are not part of a value', () => {
  assert.equal(withoutPlace('Month: March، Amount: ١٬٢٥٠ في الصف 6'), 'Month: March، Amount: ١٬٢٥٠');
  assert.equal(withoutPlace('بالقيم يناير و950 في ورقة Notes من ملف "My Plan"'), 'بالقيم يناير و950');
  assert.equal(withoutPlace('بالقيم "January" و "950"'), 'بالقيم "January" و "950"');
});
test('spoken values without quotes', () => {
  const p = [{ name: 'value1', label: '' }, { name: 'value2', label: '' }];
  assert.deepEqual(bindLocal(p, 'نفذي مهارة إدخال البيانات بالقيم يناير و950.'), { value1: 'يناير', value2: '950' });
  assert.deepEqual(bindLocal(p, 'run it with the values January and 950'), { value1: 'January', value2: '950' });
  assert.deepEqual(bindLocal(p, 'بالقيم يناير'), {});
});

function world({ blocked = null, think = null, fail = {} } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-s-')), skills = new SkillStore(dir), sent = [], cells = {};
  skills.saveReviewed({ name: 'اختبار إدخال بيانات إكسل', candidate: learn(lesson()) });
  const books = [book(1, 'C:\\w\\Other.xlsx'), { ...book(2, place.path), saved: true }];
  const value = (f) => (/^=E4\*2$/.test(f) ? Number(cells.E4) * 2 : f);
  const host = { async call(cmd, a) {
    if (cmd === 'observe') return { window: { window: host.front || 1, process: 'EXCEL', title: 'x' }, windows: [], elements: [], area: [0, 0, 9, 9] };
    if (cmd === 'excel-books') return books;
    if (cmd === 'focus') { host.front = a.window; return true; }
    if (cmd === 'excel-write') { if (fail[a.cell]) throw Object.assign(new Error('x'), { code: fail[a.cell] }); cells[a.cell] = a.text; }
    sent.push([cmd, a.path || a.window, a.cell || a.keys]);
    const one = (n) => ({ cell: n, kind: /^=/.test(cells[n]) ? 'formula' : 'text', formula: cells[n], value: value(cells[n]), text: String(value(cells[n])), error: false });
    return cmd === 'excel-read' ? a.cells.map(one) : cmd === 'excel-write' ? one(a.cell) : true;
  } };
  const engine = new Agent({ host, think, sight: () => 'full', settle: 1 });
  const tm = new TaskManager({ skills, runs: new RunStore(dir), adapters: {}, settings: () => ({ lang: 'ar' }), desktop: { plan: async () => null }, live: { engine, ready: () => blocked, bind: async () => ({}) } });
  return { tm, sent, cells, skills };
}
const SAID = 'نفّذ مهارة اختبار إدخال بيانات إكسل بالقيم "January" و "950"';
test('a named skill runs exactly as taught, by voice and with live execution on, and never through the model', async () => {
  for (const blocked of [null, 'agent_no_provider']) {
    const w = world({ blocked, think: async () => { throw new Error('the model must not be asked'); } });
    await w.tm.handleText(SAID, 'voice');
    assert.equal(w.tm.task.state, 'approval');
    assert.deepEqual(w.tm.task.plan.args, { value1: 'January', value2: '950' });
    assert.equal(w.sent.length, 0, 'something ran before approval');
    await w.tm.handleText('نعم', 'voice'); await w.tm.loop;
    assert.equal(w.tm.task.state, 'verified', JSON.stringify(w.tm.task.verification));
    assert.deepEqual(w.cells, { D4: 'January', E4: '950', F4: '=E4*2' });
    assert.ok(w.sent.every(([, to]) => to === place.path || to === 2), 'another workbook was touched');
    assert.match(w.tm.task.verification.say.ar, /January في D4.*950 في E4.*F4 طلعت 1900.*وحفظت الملف/);
  }
});
test('an answer to a pending method is a yes, a no, new values or asked again, never a task of its own', async () => {
  for (const [said, state] of [['نعم، نفذي.', 'verified'], ['إيه تمام سويها', 'verified'], ['yes, go ahead please', 'verified'], ['لا', 'cancelled'], ['لا تنفذي', 'cancelled'], ['نعم بس لحظة أشوف الجدول', 'approval'], ['لا أدري والله', 'approval']]) {
    const w = world({ think: async () => { throw new Error('general execution was started'); } });
    await w.tm.handleText(SAID, 'voice');
    await w.tm.handleText(said, 'voice'); await w.tm.loop;
    assert.equal(w.tm.task.state === 'stopped' ? 'cancelled' : w.tm.task.state, state, said);
    assert.ok(w.tm.task.skillId, said);
    if (state !== 'verified') assert.deepEqual(w.cells, {}, said);
  }
  const w = world(); await w.tm.handleText(SAID); await w.tm.handleText('لا، بالقيم "May" و "40"');
  assert.deepEqual(w.tm.task.plan.args, { value1: 'May', value2: '40' });
});
test('live execution still sees and fills cells when the accessibility tree is stalled', async () => {
  const sent = []; let shown = '';
  const host = { async call(cmd, a) {
    if (cmd === 'observe') return { window: { window: 4, process: 'EXCEL', app: 'Excel', title: 'P.xlsx' }, windows: [], elements: [], slow: true, area: [0, 0, 9, 9] };
    if (cmd === 'excel-grid') return { window: 4, path: 'P', sheet: 'S', cells: [{ name: 'B2', value: '120' }, { name: 'B5', state: 'focused' }] };
    sent.push([cmd, a.cell || a.text]); return true;
  } };
  const replies = [(o) => { shown = o.user; return JSON.stringify({ actions: [{ type: 'type', element: 2, text: '=SUM(B2:B4)', enter: true }] }); }, () => JSON.stringify({ finish: { status: 'done', message: 'x' } }), () => '{"achieved":true}'];
  const agent = new Agent({ host, think: async (o) => replies.shift()(o), sight: () => 'text', settle: 1 });
  assert.equal((await agent.run(createSession({ text: 'اجمع' }), {})).status, 'done');
  assert.match(shown, /DataItem "B2" = "120"/);
  assert.deepEqual(sent, [['excel-select', 'B5'], ['type', '=SUM(B2:B4)']]);
});
test('a cell Excel refuses is a failure, not a success', async () => {
  const w = world({ fail: { E4: 'cell_refused' } });
  await w.tm.handleText(SAID); await w.tm.handleText('نعم'); await w.tm.loop;
  assert.equal(w.tm.task.state, 'blocked');
  assert.equal(w.tm.task.verification.code, 'cell_refused');
  assert.equal(w.cells.F4, undefined);
});
test('requests that do not name the skill are left to live execution', () => {
  const { tm } = world();
  for (const t of ['افتح إكسل', 'اكتب بيانات العملاء في إكسل', 'احسب المجموع']) assert.equal(tm.asksForMethod(t), null, t);
  assert.ok(matchSkill('سوي مهارة إدخال بيانات إكسل', tm.workflows()).sure);
});
