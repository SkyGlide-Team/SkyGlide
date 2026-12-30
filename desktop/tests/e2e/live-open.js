'use strict';
// A quiet spoken "open Chrome", then an app that is not installed, through real Gemini Live
// in a profile with no skills. Opens a blank Chrome window and Calculator, and closes only those.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { instrument, ps, wav, writeWav } = require('./live');

const LEAD_SECONDS = 9;
const rms = (pcm) => { let n = 0; for (let i = 0; i + 1 < pcm.length; i += 2) n += (pcm.readInt16LE(i) / 32768) ** 2; return Math.sqrt(n / (pcm.length / 2)); };
/** Median voice pitch from autocorrelation of the loud 40 ms frames. */
function pitch(samples, rate = 24000) {
  const size = Math.round(rate * 0.04), found = [];
  for (let at = 0; at + size * 2 < samples.length; at += size) {
    let energy = 0;
    for (let i = 0; i < size; i++) energy += samples[at + i] ** 2;
    if (Math.sqrt(energy / size) < 1500) continue;
    let best = 0, lag = 0;
    for (let l = Math.floor(rate / 400); l < rate / 75; l++) { let c = 0; for (let i = 0; i < size; i += 2) c += samples[at + i] * samples[at + i + l]; if (c > best) { best = c; lag = l; } }
    if (best * 2 > energy * 0.5) found.push(rate / lag);
  }
  return Math.round(found.sort((a, b) => a - b)[found.length >> 1] || 0);
}

module.exports = async (s) => {
  s.quiet = true;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-live-clips-'));
  const file = (n) => path.join(dir, n);
  fs.writeFileSync(file('request.json'), JSON.stringify([{ text: 'افتحي كروم', path: file('chrome.wav') }, { text: 'افتحي فوتوشوب', path: file('missing.wav') }, { text: 'افتحي الحاسبة', path: file('calc.wav') }]));
  ps('make-voice.ps1', ['-Request', file('request.json')]);
  const first = wav(file('chrome.wav')), quiet = Buffer.from(first.pcm);
  const gain = 0.011 / rms(quiet); // below the 0.017 that used to be needed
  for (let i = 0; i + 1 < quiet.length; i += 2) quiet.writeInt16LE(Math.round(quiet.readInt16LE(i) * gain), i);
  writeWav(file('device.wav'), first.rate, Buffer.concat([Buffer.alloc(first.rate * 2 * LEAD_SECONDS), quiet, Buffer.alloc(first.rate * 2)]));
  const noise = Buffer.alloc(first.rate * 2);
  for (let i = 0; i < noise.length; i += 2) noise.writeInt16LE(Math.round((Math.random() - 0.5) * 6000), i);
  writeWav(file('noise.wav'), first.rate, noise);
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${file('device.wav')}%noloop`, '--autoplay-policy=no-user-gesture-required'];
  const timeline = () => s.overlay.evaluate(() => window.__log);
  const windows = () => ['chrome', 'ApplicationFrameHost', 'CalculatorApp'].flatMap((n) => JSON.parse(ps('window.ps1', ['-Handles', n]) || '[]'));
  const FAILED = /ما تم|ما قدرت|ما لقيت|ما حصلت|للأسف|مو موجود|مو مثبت|صلاحي|قدراتي/;
  const WORKED = /مفتوح|فتحت|انفتح|تم فتح|جاهز\S* قدام/;
  /** What Gemini says after the desktop answered this request: the first reply that was really played. */
  const finalReply = (since, code) => until(`a spoken result after ${code}`, async () => {
    const log = (await timeline()).filter((e) => e.at >= since);
    const answered = log.find((e) => e.type === 'tool' && e.phase === 'answered');
    if (!answered) return false;
    assert.equal(answered.code, code, 'Gemini was given another result');
    const reply = log.find((e) => e.type === 'transcript' && e.speaker === 'model' && e.at > answered.at && (WORKED.test(e.text) || FAILED.test(e.text)));
    return reply && await s.overlay.evaluate(([a, b]) => window.__levels.some(([at, v]) => at > a && at < b && v > 0.01), [answered.at, reply.at + 500]) && reply.text;
  }, 30000);
  const speak = (label) => s.overlay.evaluate(([l, d]) => window.__say(l, d), [label, fs.readFileSync(file(`${label}.wav`)).toString('base64')]);
  const FINAL = ['verified', 'completed', 'blocked', 'stopped'];
  /** One spoken request for an installed app: native window, then a matching spoken result. */
  const opens = async (previous, app, spokenName) => {
    const t = await until(`a task for ${app}`, async () => { const x = (await s.state()).task; return x?.id && x.id !== previous && x; }, 40000);
    const done = await until(`${app} to open`, async () => { const x = (await s.state()).task; return x.id === t.id && FINAL.includes(x.state) && x; }, 30000);
    const added = windows().filter((h) => !before.includes(h) && !opened.includes(h));
    opened.push(...added);
    assert.equal(done.directPlan.app, app);
    assert.equal(done.state, 'verified', JSON.stringify(done.verification));
    assert.ok(added.length >= 1, 'no new window exists');
    const said = await finalReply(Date.parse(t.createdAt) - 3000, 'verified');
    assert.match(said, spokenName);
    assert.match(said, WORKED);
    assert.doesNotMatch(said, FAILED);
    return { id: t.id, transcript: t.utterances[0].text, app, state: done.state, newWindows: added.length, said, openMs: Date.parse(done.updatedAt) - Date.parse(done.createdAt) };
  };
  const opened = [];
  const before = windows();
  try {
    await s.launch();
    assert.deepEqual((await s.state()).skills, []);
    await s.overlay.evaluate(instrument);
    await s.invoke('settings:set', { voice: 'on', act: true });
    await s.overlay.getByTestId('live-toggle').click();
    const chrome = await opens(null, 'Google Chrome', /كروم|chrome|متصفح/i);
    s.check('Quiet «افتحي كروم»: Chrome opened and the spoken result agrees', { ...chrome, clipRms: Number(rms(quiet).toFixed(4)) });
    await sleep(1500);
    await speak('calc');
    s.check('Then «افتحي الحاسبة»: a second app opened and the spoken result agrees', await opens(chrome.id, 'Calculator', /حاسبة|calculator/i));

    await sleep(1500);
    const lastTask = (await s.state()).task.id;
    await speak('noise');
    await sleep(8000);
    assert.equal((await s.state()).task.id, lastTask, 'noise started a task');
    s.check('A loud noise burst starts nothing', { barged: (await timeline()).findLast((e) => e.type === 'clip').at < ((await timeline()).findLast((e) => e.type === 'barge')?.at || 0) });

    const at = Date.now();
    await speak('missing');
    const notice = s.overlay.getByTestId('notice');
    await notice.waitFor({ timeout: 25000 });
    await until('the missing-app notice', async () => (await notice.getAttribute('data-code')) === 'app_not_found', 20000);
    const shown = { code: await notice.getAttribute('data-code'), text: await notice.textContent() };
    assert.equal(shown.code, 'app_not_found');
    await s.shot('missing-app');
    const told = await finalReply(at, 'app_not_found');
    assert.match(told, FAILED);
    assert.doesNotMatch(told, /انفتح|تم فتح|مفتوح|جاهز/);
    s.check('A missing app: the visible and the spoken failure agree', { shown, told });

    const replies = (await timeline()).filter((e) => e.type === 'transcript' && e.speaker === 'model').map((e) => e.text);
    assert.match(replies.join(' '), /أبشر|ابشر|الحين|وش|تبغ|قدامك|من عيوني|مو /);
    assert.doesNotMatch(replies.join(' '), /دلوقتي|عايز|إزاي|ازاي|مش |كده/);
    s.check('Replies use Saudi wording and no Egyptian wording', { replies, withheld: (await timeline()).filter((e) => e.type === 'withheld').map((e) => e.text) });
    const state = await s.state();
    assert.deepEqual(state.skills, []);
    assert.equal(state.recording, null);
    s.check('No skill was needed, recorded or saved', { skills: 0 });
    const samples = Int16Array.from((await s.overlay.evaluate(() => window.__heard)).flat());
    writeWav(path.join(s.out, 'gemini-reply.wav'), 24000, Buffer.from(samples.buffer));
    const hz = pitch(samples);
    assert.ok(hz > 165, `reply pitch ${hz} Hz is not in the usual female range`);
    s.check('The reply voice is feminine', { model: 'gemini-live-1', preset: 'Sulafat', language: 'ar-SA', medianPitchHz: hz });
  } finally {
    s.report.timeline = (await timeline().catch(() => [])).filter((e) => !['audio', 'play', 'play-stop'].includes(e.type));
    for (const h of opened) ps('window.ps1', ['-Close', h]);
    fs.rmSync(dir, { recursive: true, force: true });
  }
};
