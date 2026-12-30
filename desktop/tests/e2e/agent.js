'use strict';
// The real app, real Excel, the real mouse and keyboard, and a real watched demonstration.
// THE MODEL IS SCRIPTED: a local server stands in for it and picks controls out of the real
// observation. This proves seeing, acting, interrupting, learning and reuse. It does not
// measure a model's understanding; that needs a provider key.
// It takes the mouse for about a minute, so it first waits until the computer is idle.
const fs = require('node:fs');
const os = require('node:os');
const http = require('node:http');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const ExcelJS = require('exceljs');
const { until, sleep } = require('./harness');
const { NativeHost } = require('../../src/agent/host');

async function waitForIdle(quiet = 15000, limit = 9 * 60000) {
  const idle = () => Number(execFileSync('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, 'fixtures', 'idle.ps1')], { encoding: 'utf8' }));
  for (const end = Date.now() + limit; Date.now() < end; await sleep(4000)) if (idle() >= quiet) return;
  throw new Error('the computer was in use the whole time; nothing was touched');
}

/** Stands in for the provider. Each reply is a function of the real screen text the app sent. */
async function scriptedModel() {
  const script = [], seen = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (d) => { body += d; });
    req.on('end', () => {
      const { messages } = JSON.parse(body), user = messages[1].content;
      const text = user[0].text, screen = { text, system: messages[0].content, pictures: user.length - 1 };
      screen.id = (role, name) => { const m = text.match(new RegExp(`^\\[(\\d+)\\] ${role} ${JSON.stringify(name).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'm')); if (!m) throw new Error(`the model was not shown ${role} ${name}`); return Number(m[1]); };
      seen.push(screen);
      let content;
      try { const next = script.shift(); if (!next) throw new Error('the script ended'); content = JSON.stringify(next(screen)); } catch (e) { screen.error = `${e.message} (${(text.match(/^\[\d+\]/gm) || []).length} controls shown)`; content = JSON.stringify({ actions: [], finish: { status: 'cannot', message: e.message } }); }
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ choices: [{ message: { content } }] }));
    });
  });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
  return { script, seen, url: `http://127.0.0.1:${server.address().port}/v1`, close: () => server.close() };
}
const act = (...actions) => ({ say: 'أشتغل عليها', actions, finish: null });
const done = (message) => () => ({ actions: [], finish: { status: 'done', message } });
const confirmed = () => ({ achieved: true, evidence: 'ظاهر في الورقة', missing: null });

module.exports = async (s) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-agent-')), file = path.join(dir, `Sales ${Date.now()}.xlsx`);
  const book = new ExcelJS.Workbook(), sheet = book.addWorksheet('Sales');
  ['Item', 'Tea', 'Coffee', 'Cake'].forEach((v, i) => { sheet.getCell(`A${i + 1}`).value = v; });
  ['Amount', 120, 340, 90].forEach((v, i) => { sheet.getCell(`B${i + 1}`).value = v; });
  await book.xlsx.writeFile(file);
  const cell = async (a) => { const b = new ExcelJS.Workbook(); await b.xlsx.load(fs.readFileSync(file)); return b.worksheets[0].getCell(a).value; };
  const model = await scriptedModel(), user = new NativeHost();
  Object.assign(s.env, { SKYGLIDE_ENV_FILE: path.join(dir, 'none'), GEMINI_API_KEY: '', OPENAI_API_KEY: '', SKYGLIDE_OPENAI_BASE_URL: model.url, SKYGLIDE_AGENT_MODEL: 'scripted' });
  s.report.model = 'SCRIPTED local stand-in, not an AI model';
  let excel = null;
  try {
    console.log('  waiting until the computer is idle');
    await waitForIdle();
    await user.start();
    // This person keeps the assistant at the bottom left, where it does not cover the cells they use.
    fs.mkdirSync(s.data, { recursive: true });
    fs.writeFileSync(path.join(s.data, 'island.json'), JSON.stringify({ right: 480, bottom: 660 }));
    await s.launch();
    assert.notEqual((await s.state()).provider.configured, 'gemini', 'a real provider is configured; this test must not reach it');
    assert.deepEqual((await s.state()).skills, []);

    // Nothing is looked at before consent.
    await s.invoke('settings:set', { onboarded: true });
    await s.workspace.getByTestId('onboard-start').click();
    await s.say('احسب مجموع المبيعات');
    await until('the consent notice', async () => (await s.state()).task?.notice?.code === 'agent_cloud_off');
    assert.equal(model.seen.length, 0);
    await s.workspace.getByTestId('allow-full').click();
    s.check('Without consent nothing was seen or sent', { requests: 0 });

    // A and H: an unseen Saudi-dialect request, an empty library, a real workbook.
    model.script.push(() => act({ type: 'open_file', path: file }),
      (o) => act({ type: 'click', element: o.id('DataItem', 'B5') }, { type: 'type', text: '=SUM(B2:B4)', enter: true }, { type: 'key', keys: 'ctrl+s' }),
      done('حسبت المجموع: 550'), confirmed);
    await s.say('افتحي ملف المبيعات واحسبي لي كم المجموع تحت الأرقام');
    const first = await s.task('verified', 60000);
    excel = (await user.call('windows')).find((w) => w.title.includes(path.basename(file, '.xlsx')));
    await until('the saved total', async () => (await cell('B5'))?.formula === 'SUM(B2:B4)', 8000);
    assert.equal((await cell('B5')).result, 550);
    assert.ok(model.seen.every((o) => o.pictures === 1));
    s.check('Live, with an empty library: opened Excel, wrote a formula with the real keyboard, saved; the file was read back independently', { steps: first.trace.map((t) => t.name), b5: await cell('B5') });
    await s.shot('live-done');

    // B: a correction while the assistant is typing.
    model.script.push((o) => act({ type: 'type', element: o.id('DataItem', 'D1'), text: 'red '.repeat(120) }),
      (o) => { assert.match(o.text, /interrupted during/); assert.match(o.text, /LATEST REQUEST: لا خليها تقرير المبيعات/); return act({ type: 'key', keys: 'esc' }, { type: 'key', keys: 'esc' }); },
      (o) => act({ type: 'type', element: o.id('DataItem', 'D1'), text: 'تقرير المبيعات', enter: true }, { type: 'key', keys: 'ctrl+s' }), done('عدلتها'), confirmed);
    await s.say('حطي عنوان في D1');
    await until('typing to begin', async () => (await s.state()).task?.trace.some((t) => t.status === 'active'), 15000);
    await sleep(700);
    await s.say('لا خليها تقرير المبيعات');
    const fixed = await s.task('verified', 40000);
    await until('the corrected title', async () => (await cell('D1')) === 'تقرير المبيعات', 8000);
    assert.equal(fixed.trace[0].status, 'stopped');
    assert.deepEqual(fixed.utterances.map((u) => u.text), ['حطي عنوان في D1', 'لا خليها تقرير المبيعات']);
    s.check('A correction cut off real typing and was carried out in the same conversation', { trace: fixed.trace.map((t) => [t.status, t.name.slice(0, 60)]), d1: await cell('D1') });

    // G: stop in the middle, and an act that needs a yes.
    model.script.push((o) => act({ type: 'type', element: o.id('DataItem', 'F1'), text: 'x'.repeat(1500) }));
    await s.say('اكتبي نص طويل');
    await until('typing to begin', async () => (await s.state()).task?.trace.some((t) => t.status === 'active'), 15000);
    await sleep(500);
    const at = Date.now();
    await s.invoke('task:stop');
    await s.task('stopped', 5000);
    const stopMs = Date.now() - at;
    await user.call('key', { window: excel.window, keys: 'esc' });
    assert.ok(stopMs < 1500, `stopping took ${stopMs} ms`);
    model.script.push((o) => act({ type: 'click', element: o.id('DataItem', 'B2'), risk: 'يحذف رقم' }), done('ما حذفت شي'), confirmed);
    await s.say('احذفي رقم الشاي');
    const asked = await s.task('approval', 20000);
    await s.shot('needs-approval');
    await s.say('لا خليه');
    await s.task('verified', 20000);
    assert.equal(await cell('B2'), 120);
    s.check('Stop cut off real typing; a risky act waited for approval and was refused', { stopMs, asked: asked.plan.route });

    // C: the user shows a method in Excel; SkyGlide watches the real input.
    await s.invoke('task:clear');
    await s.workspace.getByTestId('nav-teach').click();
    await s.workspace.getByTestId('source-desktop').click();
    await s.workspace.getByTestId('teach-start').click();
    await until('watching to start', async () => { const r = (await s.state()).recording; return r && !r.starting; });
    const stepOf = (o, typed) => o.text.match(new RegExp(`^(s\\d+): type "${typed}"`, 'm'))[1];
    model.script.push((o) => ({ name: 'كشف المبيعات', objective: 'إضافة صف لشهر جديد مع مجموعه', values: [{ steps: [stepOf(o, 'December')], label: 'الشهر' }, { steps: [stepOf(o, '700')], label: 'المبلغ' }], optional: [], notes: [] }));
    await user.call('focus', { window: excel.window }); // the person turns to Excel
    const show = async (name, text) => {
      const o = await user.call('observe', { window: excel.window, max: 1000 }), target = o.elements.find((e) => e.role === 'DataItem' && e.name === name);
      if (target) await user.call('click', { window: excel.window, element: target.id });
      else await user.call('excel-select', { ...(await user.call('excel-books')).find((b) => b.path === file), cell: name }); // an Excel whose accessibility tree is stalled
      await sleep(500);
      await user.call('type', { window: excel.window, text }); await sleep(250);
      await user.call('key', { window: excel.window, keys: 'enter' }); await sleep(350);
    };
    await show('A8', 'December'); await show('B8', '700'); await show('C8', '=B8*2');
    await s.overlay.getByTestId('overlay-teach-stop').click();
    await s.workspace.getByTestId('skill-save').waitFor();
    await s.shot('review');
    assert.equal((await s.state()).skills.length, 0, 'saved before review');
    await s.workspace.getByTestId('skill-save').click();
    await s.workspace.getByTestId('page-skill').waitFor();
    const skill = (await s.state()).skills[0], v = skill.versions[0];
    assert.deepEqual(v.steps.filter((x) => x.action === 'fill').map((x) => [x.target.name, x.example, !!x.param]), [['A8', 'December', true], ['B8', '700', true], ['C8', '=B8*2', false]]);
    const cells = v.steps.filter((x) => x.target.role === 'DataItem').map((x) => x.target.name);
    assert.ok(cells.every((c) => ['A8', 'B8', 'C8'].includes(c)), `cells nobody touched were recorded: ${cells}`);
    assert.doesNotMatch(JSON.stringify(v.steps), /"(?:x|y|at|box)":/);
    await s.shot('skill');
    s.check('A real demonstration was watched, understood as steps, reviewed and saved', { route: v.route, values: v.params, steps: v.steps.map((x) => [x.action, x.target.name, x.example ?? x.key]) });

    // F and D: after a restart, other wording and new data, without any model.
    await s.restart();
    assert.equal((await s.state()).skills.length, 1);
    await s.invoke('settings:set', { sight: 'off' });
    const before = model.seen.length;
    await user.call('focus', { window: excel.window });
    await s.say('سوي لي كشف مبيعات بنفس طريقتي "January" و "950"');
    const plan = await s.task('approval');
    assert.deepEqual(plan.plan.args, { value1: 'January', value2: '950' });
    await s.shot('reuse-plan');
    await s.overlay.getByTestId('approve').click();
    const reused = await s.task('verified', 60000);
    await user.call('key', { window: excel.window, keys: 'ctrl+s' });
    await until('the reused result', async () => (await cell('A8')) === 'January' && (await cell('B8')) === 950 && (await cell('C8'))?.formula === 'B8*2', 8000);
    assert.equal(model.seen.length, before, 'the model was contacted without consent');
    await s.shot('reused');
    s.check('After a restart the skill ran with other wording and new values, kept the taught formula, and used no model', { method: reused.verification.method, a8: await cell('A8'), b8: await cell('B8'), c8: await cell('C8') });
  } finally {
    s.report.modelErrors = model.seen.map((o) => o.error).filter(Boolean);
    excel ||= (await user.call('windows').catch(() => [])).find((w) => w.title.includes(path.basename(file, '.xlsx')));
    if (excel) { await user.call('key', { window: excel.window, keys: 'ctrl+s' }).catch(() => {}); await sleep(600); await user.call('key', { window: excel.window, keys: 'alt+f4' }).catch(() => {}); }
    user.close(); model.close();
  }
};
module.exports.waitForIdle = waitForIdle;
