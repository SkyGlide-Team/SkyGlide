'use strict';
// REAL Gemini Live and a REAL model operating REAL Excel, from an empty skill library. May be billed.
// Synthesized Arabic speech enters through a virtual microphone; the physical one is not used.
// The only document is a workbook made here, and the results are read back from its file.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const ExcelJS = require('exceljs');
const { until, sleep } = require('./harness');
const { instrument, ps, writeWav } = require('./live');
const { NativeHost } = require('../../src/agent/host');
const { waitForIdle } = require('./agent');
const { fence } = require('./excel-skill');

const CLIPS = {
  hello: 'هلا، كيف حالك اليوم؟',
  sum: 'احسبي لي مجموع المبالغ اللي في العمود الثاني وحطيه تحتها',
  title: 'اكتبي في الخلية دي واحد، تقرير يناير',
  fix: 'لا لا، خليها تقرير فبراير',
  tell: 'كلميني عن مدينة الرياض بخمس جمل طويلة',
  stop: 'وقفي',
  follow: 'وش آخر شي كتبتيه في الجدول؟'
};
module.exports = async (s) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-live-agent-')), file = path.join(dir, `Sales ${Date.now()}.xlsx`);
  const items = Object.entries(CLIPS).map(([k, text]) => ({ text, path: path.join(dir, `${k}.wav`) }));
  fs.writeFileSync(path.join(dir, 'request.json'), JSON.stringify(items));
  ps('make-voice.ps1', ['-Request', path.join(dir, 'request.json')]);
  writeWav(path.join(dir, 'silence.wav'), 16000, Buffer.alloc(64000));
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${path.join(dir, 'silence.wav')}`, '--autoplay-policy=no-user-gesture-required'];
  const book = new ExcelJS.Workbook(), sheet = book.addWorksheet('Sales');
  ['Item', 'Tea', 'Coffee', 'Cake'].forEach((v, i) => { sheet.getCell(`A${i + 1}`).value = v; });
  ['Amount', 120, 340, 90].forEach((v, i) => { sheet.getCell(`B${i + 1}`).value = v; });
  await book.xlsx.writeFile(file);
  const user = new NativeHost(), figures = s.report.figures = {};
  let excel = null, guard = null;
  const saved = async (a) => { await user.call('key', { window: excel.window, keys: 'ctrl+s' }); await sleep(1500); const b = new ExcelJS.Workbook(); await b.xlsx.load(fs.readFileSync(file)); return b.worksheets[0].getCell(a).value; };
  const log = () => s.overlay.evaluate(() => window.__log);
  const say = (k) => s.overlay.evaluate(([l, d]) => window.__say(l, d), [k, fs.readFileSync(path.join(dir, `${k}.wav`)).toString('base64')]);
  const reply = async (since, ms = 30000) => until('a spoken reply', async () => (await log()).find((e) => e.at > since && e.type === 'transcript' && e.speaker === 'model'), ms);
  const quiet = () => until('silence', async () => { const l = await s.overlay.evaluate(() => window.__levels.slice(-40)); return l.length === 0 || l.every(([, v]) => v < 0.002); }, 45000);
  const settle = (old) => until('the task to end', async () => { guard.check(); const t = (await s.state()).task; return t?.id && t.id !== old && ['verified', 'blocked', 'stopped', 'mismatch', 'uncertain', 'clarify', 'approval', 'completed'].includes(t.state) && t; }, 150000);
  const view = (t) => ({ state: t.state, heard: t.utterances.map((u) => u.text), steps: t.trace.map((x) => [x.status, x.name.slice(0, 70)]), result: t.verification?.detail || t.message });
  try {
    await waitForIdle();
    await s.launch();
    const state = await s.state();
    assert.equal(state.provider.configured, 'gemini');
    assert.deepEqual(state.skills, []);
    await s.overlay.evaluate(instrument);
    await user.call('start', { file });
    excel = await until('Excel', async () => (await user.call('windows')).find((w) => w.title.includes(path.basename(file, '.xlsx'))), 40000);
    await sleep(3000);

    guard = fence(s, user, file);
    // The person gives the three permissions in the island itself.
    const id = (x) => s.overlay.getByTestId(x);
    await id('live-toggle').click();
    await id('perm-act').check(); await id('perm-sight').selectOption('full');
    let at = Date.now();
    await id('perm-save').click();
    await until('listening', async () => { const l = (await s.state()).live; if (l.phase === 'error') throw Object.assign(new Error(`BLOCKED by the provider or device: ${l.code}`), { fatal: true }); return l.phase === 'listening'; }, 30000);
    figures.connectMs = Date.now() - at;
    await s.shot('listening');
    s.check('REAL Gemini Live: connected and listening', { connectMs: figures.connectMs });

    await guard.ready(excel.window); at = Date.now(); await say('hello');
    const hello = await reply(at);
    assert.ok((await log()).some((e) => e.at > at && e.type === 'play'), 'no reply audio was played');
    s.check('Spoken Arabic was heard and answered aloud', { said: hello.text });
    await quiet();

    await guard.ready(excel.window);
    at = Date.now(); await say('sum');
    const sum = await settle(null);
    await s.shot('sum');
    const b5 = await saved('B5');
    s.report.sum = { ...view(sum), b5 };
    assert.equal(b5?.result ?? b5, 550, `B5 is ${JSON.stringify(b5)}`);
    figures.sumMs = Date.now() - at;
    s.check('A spoken, untaught request in Saudi Arabic was carried out in Excel; the file holds 550', { ...view(sum), b5, spoken: (await reply(at)).text });
    await quiet();

    await guard.ready(excel.window);
    await say('title');
    await until('the work to start', async () => { const t = (await s.state()).task; return t?.id !== sum.id && t?.state === 'running'; }, 25000);
    await sleep(1200);
    const cut = Date.now(); await say('fix');
    await until('the task to pause', async () => (await log()).some((e) => e.at > cut && e.type === 'barge'), 5000);
    const fixed = await settle(sum.id);
    const d1 = await saved('D1');
    s.report.correction = { ...view(fixed), d1 };
    assert.match(String(d1), /فبراير/); assert.doesNotMatch(String(d1), /يناير/);
    s.check('A spoken correction during the work changed the result', { ...view(fixed), d1 });
    // The result of the correction is spoken too; let it finish before asking something else.
    const answered = await until('the result to be handed over', async () => (await log()).findLast((e) => e.type === 'tool' && e.phase === 'answered' && e.code !== 'interrupted'), 10000);
    const told = await reply(answered.at); s.report.correction.spoken = told.text;
    await sleep(1500); await quiet();

    await guard.ready(excel.window); at = Date.now(); await say('tell');
    const asked = await until('the question to be heard', async () => (await log()).find((e) => e.at > at && e.type === 'transcript' && e.speaker === 'user'), 25000);
    await until('the reply to be heard', async () => (await log()).some((e) => e.at > asked.at && e.type === 'play'), 25000);
    await sleep(2500);
    const stop = Date.now(); await say('stop');
    const silenced = await until('playback to be cut', async () => (await log()).find((e) => e.at > stop && e.type === 'barge'), 5000);
    figures.bargeInMs = silenced.at - stop;
    await sleep(600);
    const after = await s.overlay.evaluate((from) => window.__levels.filter(([t]) => t > from + 300).map(([, v]) => v), silenced.at);
    assert.ok(after.length === 0 || Math.max(...after) < 0.004, `the reply went on after the interruption: ${Math.max(...after)}`);
    await sleep(900);
    s.check('«وقفي» cut the spoken reply', { afterClipStartMs: figures.bargeInMs });
    await sleep(4000); await quiet(); // its own short answer

    await guard.ready(excel.window); at = Date.now(); await say('follow');
    const followed = await until('the follow-up to be heard', async () => (await log()).find((e) => e.at > at && e.type === 'transcript' && e.speaker === 'user' && /كتبت/.test(e.text)), 25000);
    // An acknowledgement is not an answer: it has to name what was written.
    const answer = await until('an answer that names what was written', async () => (await log()).find((e) => e.at > followed.at && e.type === 'transcript' && e.speaker === 'model' && /فبراير/.test(e.text)), 90000);
    s.check('A follow-up was answered correctly in the same conversation', { asked: followed.text, said: answer.text });
    const events = await log();
    assert.equal(events.filter((e) => e.type === 'mic-open').length, 1);
    assert.deepEqual((await s.state()).skills, []);
    await id('live-toggle').click();
    await until('the conversation to end', async () => (await s.state()).live.phase === 'idle');
    s.check('One press started it, one press ended it; nothing was saved as a skill', {});
  } finally {
    guard?.end();
    s.report.timeline = s.overlay ? (await log().catch(() => [])).filter((e) => ['clip', 'transcript', 'state', 'barge', 'tool', 'task'].includes(e.type)) : [];
    console.log('  figures', JSON.stringify(figures));
    if (excel) { await user.call('key', { window: excel.window, keys: 'ctrl+s' }).catch(() => {}); await sleep(800); await user.call('key', { window: excel.window, keys: 'alt+f4' }).catch(() => {}); }
    user.close();
  }
};
