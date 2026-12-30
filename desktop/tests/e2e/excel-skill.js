'use strict';
// Teaching and reusing a method on cells, in the REAL desktop Excel, with real mouse, keyboard and paste.
// No model and no network. Every result is read back from the saved file by another library.
// Excel runs as its own process here, so workbooks the user has open are never touched.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const ExcelJS = require('exceljs');
const { until, sleep } = require('./harness');
const { NativeHost } = require('../../src/agent/host');
const { waitForIdle } = require('./agent');

const powershell = (...args) => execFileSync('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', ...args], { encoding: 'utf8' });
const excel = (window, what, file) => powershell('-File', path.join(__dirname, 'fixtures', 'excel.ps1'), '-Window', String(window), '-Do', what, ...(file ? ['-File', file] : []));
async function workbook(file) {
  const b = new ExcelJS.Workbook(), s = b.addWorksheet('January'); b.addWorksheet('Notes');
  ['Month', 'Amount', 'Total', '', 2].forEach((v, i) => { if (v !== '') s.getCell(1, i + 1).value = v; });
  await b.xlsx.writeFile(file);
}
async function read(file, ...cells) {
  const b = new ExcelJS.Workbook(); await b.xlsx.load(fs.readFileSync(file));
  return cells.map((a) => { const v = b.getWorksheet('January').getCell(a).value; return v?.formula ? { formula: v.formula, result: v.result } : v; });
}

/** The person's lesson, with real input: Month and Amount are entered, Total is a formula. Saved as «كشف مبيعات الشهر». */
async function teach(s, user, win, boxes, keepClip) {
  const type = (text) => user.call('type', { window: win.window, text }), key = (keys) => user.call('key', { window: win.window, keys });
  const click = async (name) => { const [x, y, w, h] = boxes[name]; await user.call('click', { window: win.window, x: Math.round(x + w / 2), y: Math.round(y + h / 2) }); };
  // The lesson: typed text, a pasted number, a formula whose reference is picked with the mouse, Bold, Save.
  await s.workspace.getByTestId('nav-teach').click(); await s.workspace.getByTestId('source-desktop').click(); await s.workspace.getByTestId('teach-start').click();
  await until('watching to start', async () => { const r = (await s.state()).recording; return r && !r.starting; });
  await user.call('focus', { window: win.window }); await sleep(900);
  await click('A2'); await sleep(90); await type('December'); await sleep(70); await key('enter'); // as quick as the lesson that failed
  keepClip(powershell('-Command', 'Get-Clipboard -Raw')); powershell('-Command', "Set-Clipboard '700'");
  await click('B2'); await sleep(90); await key('ctrl+v'); await sleep(90); await key('enter'); await sleep(300);
  await click('C2'); await sleep(200); await type('='); await sleep(150); await click('B2'); await sleep(250); await type('*$E$1'); await sleep(100); await key('enter'); await sleep(400);
  await click('A2'); await sleep(300); await key('ctrl+b'); await sleep(200); await key('ctrl+s'); await sleep(1200);
  await s.overlay.getByTestId('overlay-teach-stop').click();
  await s.workspace.getByTestId('skill-save').waitFor();
  await s.shot('review');
  const recId = fs.readdirSync(path.join(s.data, 'recordings'))[0];
  const { candidate, events } = JSON.parse(fs.readFileSync(path.join(s.data, 'recordings', recId, 'meta.json'), 'utf8'));
  s.report.events = events.map((e) => [e.t - events[0].t, e.event, e.keys || e.cell || e.cells?.map((c) => `${c.cell}: ${c.formula}`) || '', e.cause || '', e.grid || '']);
  s.report.steps = candidate.steps.map((x) => [x.action, x.target.name, x.example ?? x.key ?? '', x.param || '', x.cell?.kind || '']);
  assert.deepEqual(candidate.notes.filter((n) => n !== 'not_understood'), []);
  assert.deepEqual(candidate.steps.filter((x) => x.action === 'fill').map((x) => [x.target.name, x.example, !!x.param]), [['A2', 'December', true], ['B2', '700', true], ['C2', '=B2*$E$1', false]]);
  assert.deepEqual(candidate.steps.slice(-3).map((x) => x.key || x.target.name), ['A2', 'ctrl+b', 'ctrl+s']);
  assert.deepEqual(candidate.params.map((p) => p.label), ['Month', 'Amount']);
  assert.deepEqual(candidate.steps.find((x) => x.target.name === 'C2').cell.refs, ['B2', '$E$1']);
  await s.workspace.getByTestId('skill-name').fill('كشف مبيعات الشهر'); await s.workspace.getByTestId('skill-save').click(); await s.workspace.getByTestId('page-skill').waitFor();
}
function restoreClip(dir, clip) {
  if (clip === null) return;
  const file = path.join(dir, 'clip.txt'); fs.writeFileSync(file, clip.replace(/\r?\n$/, ''));
  try { powershell('-Command', `$t = [IO.File]::ReadAllText('${file.replace(/'/g, "''")}'); if ($t) { Set-Clipboard -Value $t }`); } finally { fs.rmSync(file); }
}
/** Around a test with a real model: the first moment another window is in front, or the task is not the expected one, everything stops. */
function fence(s, user, file, expected = () => true) {
  const name = path.basename(file, '.xlsx'); let broken = null, busy = false;
  const timer = setInterval(async () => {
    if (busy || broken) return; busy = true;
    try {
      const t = (await s.state()).task;
      if (t?.state !== 'running') return;
      const { window } = await user.call('observe', { bare: 1 });
      const why = !window?.title.includes(name) ? `another window came to the front: ${window?.process}` : !expected(t) ? 'the task left the saved method' : null;
      if (why) { broken = why; await s.invoke('task:stop'); await s.invoke('live:stop').catch(() => {}); }
    } catch { /* the app is closing */ } finally { busy = false; }
  }, 150);
  return { check: () => { if (broken) throw Object.assign(new Error(`STOPPED by the test fence: ${broken}`), { fatal: true }); }, async ready(window) { await user.call('focus', { window }); await sleep(250); const { window: w } = await user.call('observe', { bare: 1 }); if (!w?.title.includes(name)) throw Object.assign(new Error('the test workbook is not in front; nothing was said'), { fatal: true }); }, end: () => clearInterval(timer) };
}
const cellBoxes = async (user, win) => Object.fromEntries((await user.call('observe', { window: win.window, max: 1500 })).elements.filter((e) => e.role === 'DataItem').map((e) => [e.name, e.box]));

module.exports = async (s) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-excel-skill-')), plan = path.join(dir, `Plan ${Date.now()}.xlsx`), other = path.join(dir, 'Other.xlsx');
  await workbook(plan); await workbook(other);
  const untouched = fs.readFileSync(other);
  Object.assign(s.env, { SKYGLIDE_ENV_FILE: path.join(dir, 'none'), GEMINI_API_KEY: '', OPENAI_API_KEY: '' });
  const user = new NativeHost(); let win = null, second = null, clip = null;
  const find = (file) => until(path.basename(file), async () => (await user.call('excel-books')).find((b) => b.path === file), 40000);
  const type = (text) => user.call('type', { window: win.window, text }), key = (keys) => user.call('key', { window: win.window, keys });
  let boxes = null;
  const run = async (text, state = 'verified') => {
    await s.invoke('task:clear'); await s.say(text);
    const p = await s.task('approval'); await s.overlay.getByTestId('approve').click();
    return { plan: p, task: await s.task(state, 60000) };
  };
  try {
    await waitForIdle();
    await user.start();
    fs.mkdirSync(s.data, { recursive: true });
    fs.writeFileSync(path.join(s.data, 'island.json'), JSON.stringify({ right: 480, bottom: 660 }));
    await s.launch();
    await s.invoke('settings:set', { onboarded: true, lang: 'ar' });
    await s.workspace.getByTestId('onboard-start').click();
    await user.call('start', { file: 'excel.exe', arguments: `/x "${plan}"` });
    win = await find(plan); await sleep(2500);
    excel(win.window, 'open', other); second = await find(other);
    await user.call('focus', { window: win.window }); await sleep(600);
    const from = Date.now(), seen = await user.call('observe', { window: win.window, max: 1500 });
    s.report.accessibility = { ms: Date.now() - from, slow: seen.slow, controls: seen.elements.length };
    boxes = Object.fromEntries(seen.elements.filter((e) => e.role === 'DataItem').map((e) => [e.name, e.box]));
    assert.ok(boxes.A2 && boxes.C2, `the test could not see the cells to click on: ${JSON.stringify(s.report.accessibility)}`);

    await teach(s, user, win, boxes, (c) => { clip = c; });
    s.check('A new method was learned from real typing, pasting and a formula picked with the mouse', { steps: s.report.steps });

    // Reuse after a restart, with another workbook in front and another sheet showing.
    await s.restart();
    await user.call('excel-select', { ...win, sheet: 'Notes', cell: 'G9' });
    await user.call('focus', { window: second.window }); await sleep(500);
    const first = await run('نفّذ مهارة كشف مبيعات الشهر بالقيم "January" و "950"');
    await s.shot('reused');
    assert.deepEqual(await read(plan, 'A2', 'B2', 'C2'), ['January', 950, { formula: 'B2*$E$1', result: 1900 }]);
    assert.ok(fs.readFileSync(other).equals(untouched));
    assert.deepEqual((await user.call('excel-read', { ...second, sheet: 'January', cells: ['A2', 'B2', 'C2'] })).map((c) => c.kind), ['empty', 'empty', 'empty']);
    s.check('January and 950 went to the taught workbook and sheet, not to the one in front; the saved file gives 1900', { file: await read(plan, 'A2', 'B2', 'C2'), said: first.task.verification.say.ar, trace: first.task.trace.map((t) => `${t.status} ${t.name}`) });

    const third = await run('سوي كشف مبيعات الشهر، Month: March، Amount: ١٬٢٥٠ في الصف 6');
    assert.deepEqual(await read(plan, 'A6', 'B6', 'C6', 'B2'), ['March', 1250, { formula: 'B6*$E$1', result: 2500 }, 950]);
    s.check('Other values in another row: the relative reference moved, the absolute one stayed', { file: await read(plan, 'A6', 'B6', 'C6'), said: third.task.verification.say.ar });

    // Closed workbook: it is opened again rather than replaced by the one that is open.
    excel(win.window, 'close'); await sleep(1500);
    await run('نفّذ مهارة كشف مبيعات الشهر بالقيم "May" و "40"');
    assert.deepEqual(await read(plan, 'A2', 'B2', 'C2'), ['May', 40, { formula: 'B2*$E$1', result: 80 }]);
    assert.ok(fs.readFileSync(other).equals(untouched));
    win = await find(plan);
    s.check('With its workbook closed, the method opened that file again and left the other workbook alone', {});

    // Someone is in the middle of an edit.
    await user.call('focus', { window: win.window }); await sleep(500); await user.call('excel-select', { ...win, sheet: 'January', cell: 'H8' }); await type('half'); await sleep(200);
    const refused = await run('نفّذ مهارة كشف مبيعات الشهر بالقيم "June" و "5"', 'blocked');
    assert.equal(refused.task.verification.code, 'excel_busy');
    await key('esc'); await sleep(300);
    assert.equal((await user.call('excel-read', { ...win, sheet: 'January', cells: ['A2'] }))[0].value, 'May');
    s.check('While a cell was being edited nothing was written, and the reason was given', { code: refused.task.verification.code });

    // A lesson stopped with a cell still open says so.
    await s.invoke('task:clear'); await s.workspace.getByTestId('nav-teach').click(); await s.workspace.getByTestId('source-desktop').click(); await s.workspace.getByTestId('teach-start').click();
    await until('watching to start', async () => { const r = (await s.state()).recording; return r && !r.starting; });
    await user.call('focus', { window: win.window }); await sleep(900);
    await user.call('excel-select', { ...win, sheet: 'January', cell: 'H8' }); await type('one'); await key('enter'); await sleep(400); await type('=B2*'); await sleep(200);
    const stopping = Date.now(); await s.overlay.getByTestId('overlay-teach-stop').click();
    await s.workspace.getByTestId('note').first().waitFor({ timeout: 20000 });
    const codes = await s.workspace.getByTestId('note').evaluateAll((n) => n.map((x) => x.dataset.code));
    assert.ok(codes.includes('cells_unread'), codes.join());
    s.check('A lesson stopped during an unfinished formula says that it is incomplete', { notes: codes, stopMs: Date.now() - stopping });
    await user.call('focus', { window: win.window }); await key('esc');
  } finally {
    restoreClip(dir, clip);
    for (const file of [plan, other]) { const b = (await user.call('excel-books').catch(() => [])).find((x) => x.path === file); if (b) { await user.call('focus', { window: b.window }).catch(() => {}); await user.call('key', { window: b.window, keys: 'esc' }).catch(() => {}); try { excel(b.window, 'quit'); } catch { /* reported by the leftover check */ } } }
    user.close();
  }
};

Object.assign(module.exports, { teach, fence, restoreClip, cellBoxes, workbook, read, excel });
