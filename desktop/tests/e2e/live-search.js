'use strict';
// Spoken web search and spoken file-name search through real Gemini Live, in a throwaway Chrome
// profile and a synthetic folder. Closes only the windows it opened.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { instrument, ps, wav, writeWav } = require('./live');

module.exports = async (s) => {
  s.quiet = true;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-live-clips-'));
  const file = (n) => path.join(dir, n);
  const fixtures = path.join(dir, 'fixture-documents');
  fs.mkdirSync(fixtures);
  fs.writeFileSync(path.join(fixtures, 'تقرير الاختبار.txt'), 'synthetic test file');
  Object.assign(s.env, { SKYGLIDE_CHROME_PROFILE: file('chrome'), SKYGLIDE_SEARCH_ROOTS: fixtures });
  fs.writeFileSync(file('request.json'), JSON.stringify([{ text: 'افتحي كروم وابحثي عن رؤية السعودية', path: file('web.wav') }, { text: 'ابحثي في جهازي عن ملف تقرير الاختبار', path: file('local.wav') }]));
  ps('make-voice.ps1', ['-Request', file('request.json')]);
  const first = wav(file('web.wav'));
  writeWav(file('device.wav'), first.rate, Buffer.concat([Buffer.alloc(first.rate * 2 * 9), first.pcm, Buffer.alloc(first.rate * 2)]));
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${file('device.wav')}%noloop`, '--autoplay-policy=no-user-gesture-required'];
  const timeline = () => s.overlay.evaluate(() => window.__log);
  const windows = () => ['chrome', 'explorer'].flatMap((n) => JSON.parse(ps('window.ps1', ['-Handles', n]) || '[]'));
  const before = windows();
  const FAILED = /ما تم|ما قدرت|ما لقيت|ما حصلت|للأسف|صلاحي|قدراتي/;
  const run = async (previous, kind, expected) => {
    const t = await until(`a ${kind} task`, async () => { const x = (await s.state()).task; return x?.id && x.id !== previous && x; }, 40000);
    const done = await until(`${kind} to end`, async () => { const x = (await s.state()).task; return x.id === t.id && ['verified', 'completed', 'blocked', 'stopped'].includes(x.state) && x; }, 45000);
    assert.equal(done.directPlan.kind, kind);
    assert.equal(done.state, 'verified', JSON.stringify(done.verification));
    const since = Date.parse(t.createdAt) - 3000;
    const said = await until(`a spoken result for ${kind}`, async () => {
      const log = (await timeline()).filter((e) => e.at >= since);
      const answered = log.find((e) => e.type === 'tool' && e.phase === 'answered');
      return answered && log.find((e) => e.type === 'transcript' && e.speaker === 'model' && e.at > answered.at && expected.test(e.text))?.text;
    }, 30000);
    assert.doesNotMatch(said, FAILED);
    return { id: t.id, heard: t.utterances[0].text, query: done.directPlan.query, detail: done.verification.detail, said };
  };
  try {
    await s.launch();
    assert.deepEqual((await s.state()).skills, []);
    await s.overlay.evaluate(instrument);
    await s.invoke('settings:set', { voice: 'on', act: true });
    await s.overlay.getByTestId('live-toggle').click();
    const web = await run(null, 'web_search', /بحث|دور/);
    assert.match(web.query, /رؤي[ةه] السعودي/);
    const shown = JSON.parse(ps('window.ps1', ['-Contains', web.query, '-Out', path.join(s.out, 'chrome-search.png')]));
    assert.equal(shown?.process, 'chrome');
    s.check('Spoken web search: Chrome shows the results for the exact query', { ...web, window: shown.title });
    await sleep(2000);
    await s.overlay.evaluate(([l, d]) => window.__say(l, d), ['local', fs.readFileSync(file('local.wav')).toString('base64')]);
    const local = await run(web.id, 'file_search', /لقيت|حصلت|تقرير/);
    assert.match(local.detail, /تقرير الاختبار\.txt/);
    s.check('Spoken computer search found the synthetic file by name', local);
    assert.deepEqual((await s.state()).skills, []);
    s.check('No skill was needed or saved', { skills: 0 });
  } finally {
    s.report.timeline = (await timeline().catch(() => [])).filter((e) => !['audio', 'play', 'play-stop'].includes(e.type));
    for (const h of windows().filter((w) => !before.includes(w))) ps('window.ps1', ['-Close', h]);
    await s.close().catch(() => {});
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 10, retryDelay: 500 });
  }
};
