'use strict';
// REAL Gemini Live asks for a method that was really taught in REAL Excel. May be billed.
// The lesson itself uses no provider. Synthesized Arabic enters through a virtual microphone.
// The only document shown to the model is a workbook made here.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { instrument, ps, writeWav } = require('./live');
const { NativeHost } = require('../../src/agent/host');
const { waitForIdle } = require('./agent');
const { teach, fence, restoreClip, cellBoxes, workbook, read, excel } = require('./excel-skill');

const CLIPS = {
  first: 'نفذي مهارة كشف مبيعات الشهر، بالقيم يناير، وتسعمية وخمسين',
  yes: 'نعم، نفذي',
  second: 'سوي لي كشف مبيعات الشهر بنفس طريقتي، بس الشهر فبراير، والمبلغ ألف ومئتين'
};
const DONE = ['verified', 'blocked', 'stopped', 'mismatch', 'uncertain', 'completed'];

module.exports = async (s) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-live-skill-')), plan = path.join(dir, `Plan ${Date.now()}.xlsx`);
  await workbook(plan);
  fs.writeFileSync(path.join(dir, 'request.json'), JSON.stringify(Object.entries(CLIPS).map(([k, text]) => ({ text, path: path.join(dir, `${k}.wav`) }))));
  ps('make-voice.ps1', ['-Request', path.join(dir, 'request.json')]);
  writeWav(path.join(dir, 'silence.wav'), 16000, Buffer.alloc(64000));
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${path.join(dir, 'silence.wav')}`, '--autoplay-policy=no-user-gesture-required'];
  const user = new NativeHost(), id = (x) => s.overlay.getByTestId(x); let win = null, clip = null, guard = null;
  const log = () => s.overlay.evaluate(() => window.__log);
  const say = (k) => s.overlay.evaluate(([l, d]) => window.__say(l, d), [k, fs.readFileSync(path.join(dir, `${k}.wav`)).toString('base64')]);
  const reply = (since, like, ms = 40000) => until(`a spoken reply with ${like}`, async () => (await log()).find((e) => e.at > since && e.type === 'transcript' && e.speaker === 'model' && like.test(e.text)), ms);
  const quiet = () => until('silence', async () => { const l = await s.overlay.evaluate(() => window.__levels.slice(-40)); return l.length === 0 || l.every(([, v]) => v < 0.002); }, 45000);
  try {
    await waitForIdle();
    await user.start();
    fs.mkdirSync(s.data, { recursive: true });
    fs.writeFileSync(path.join(s.data, 'island.json'), JSON.stringify({ right: 480, bottom: 660 }));
    await s.launch();
    await s.invoke('settings:set', { onboarded: true, lang: 'ar' });
    await s.workspace.getByTestId('onboard-start').click();
    await user.call('start', { file: 'excel.exe', arguments: `/x "${plan}"` });
    win = await until('Excel', async () => (await user.call('excel-books')).find((b) => b.path === plan), 40000);
    await sleep(2500); await user.call('focus', { window: win.window }); await sleep(500);
    await teach(s, user, win, await cellBoxes(user, win), (c) => { clip = c; });
    s.check('The method was taught in real Excel, without a provider', { steps: s.report.steps });
    assert.equal((await s.state()).provider.configured, 'gemini');
    if (process.env.SKYGLIDE_E2E_DRY) return; // everything but the provider

    await s.overlay.evaluate(instrument);
    await id('live-toggle').click();
    await id('perm-act').check(); await id('perm-sight').selectOption('full');
    await id('perm-save').click();
    await until('listening', async () => { const l = (await s.state()).live; if (l.phase === 'error') throw Object.assign(new Error(`BLOCKED by the provider or device: ${l.code}`), { fatal: true }); return l.phase === 'listening'; }, 30000);

    guard = fence(s, user, plan, (t) => !!t.skillId);
    let last = null;
    for (const [clipName, month, amount, total] of [['first', /يناير|January/i, 950, 1900], ['second', /فبراير|February/i, 1200, 2400]]) {
      await guard.ready(win.window);
      const at = Date.now(); await say(clipName);
      const asked = await until('the method to ask for approval', async () => { guard.check(); const t = (await s.state()).task; if (t?.id && t.id !== last && DONE.includes(t.state)) throw Object.assign(new Error(`ended early: ${JSON.stringify([t.state, t.skillName, t.utterances, t.message])}`), { fatal: true }); return t?.id !== last && t?.state === 'approval' && t; }, 45000);
      last = asked.id;
      s.report[clipName] = { heard: asked.utterances.map((u) => u.text), skill: asked.skillName, values: asked.args };
      assert.equal(asked.skillName, 'كشف مبيعات الشهر'); assert.match(asked.args.value1, month);
      await s.shot(`${clipName}-asks`);
      const question = await reply(at, /./); await sleep(1200); await quiet(); await sleep(400);
      await guard.ready(win.window); const agreed = Date.now(); await say('yes');
      const t = await until('the method to finish', async () => { guard.check(); const x = (await s.state()).task; return x.id === last && DONE.includes(x.state) && x; }, 60000);
      Object.assign(s.report[clipName], { question: question.text, state: t.state, trace: t.trace.map((x) => `${x.status} ${x.name}`), result: t.verification });
      assert.equal(t.state, 'verified', JSON.stringify(t.verification));
      const file = await read(plan, 'A2', 'B2', 'C2');
      assert.match(file[0], month); assert.deepEqual(file.slice(1), [amount, { formula: 'B2*$E$1', result: total }]);
      const spoken = await reply(agreed, new RegExp(`${total}|${String(total).replace(/(\d)(\d{3})$/, '$1[,،٬. ]?$2')}|ألف|الف`));
      assert.ok((await log()).some((e) => e.at > agreed && e.type === 'play'), 'no reply audio was played');
      s.report[clipName].spoken = spoken.text;
      await s.shot(`${clipName}-done`);
      s.check(`By voice: the saved method ran with ${amount}; the saved file holds the formula and ${total}, and Gemini said so`, { ...s.report[clipName], file });
      await sleep(1500); await quiet();
    }
    await id('live-toggle').click();
    await until('the conversation to end', async () => (await s.state()).live.phase === 'idle');
  } finally {
    guard?.end();
    s.report.timeline = s.overlay ? (await log().catch(() => []) || []).filter((e) => ['clip', 'transcript', 'state', 'barge', 'tool', 'task'].includes(e.type)) : [];
    restoreClip(dir, clip);
    const b = (await user.call('excel-books').catch(() => [])).find((x) => x.path === plan);
    if (b) { await user.call('focus', { window: b.window }).catch(() => {}); await user.call('key', { window: b.window, keys: 'esc' }).catch(() => {}); excel(b.window, 'quit'); }
    user.close();
  }
};
