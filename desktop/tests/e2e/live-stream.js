'use strict';
// One live conversation, one click: several spoken turns, barge-ins, a dropped socket and more
// turns, all on the same microphone stream. Measures when reply audio is first heard and how fast
// it goes quiet. Synthesized speech through a virtual microphone; the physical mic is not used.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { instrument, ps, wav } = require('./live');

const CLIPS = {
  tell: 'كلميني عن مدينة الرياض بخمس جمل طويلة',
  more: 'كلميني عن البحر الأحمر بخمس جمل طويلة',
  stop: 'وقفي',
  calc: 'افتحي الحاسبة',
  paint: 'افتحي الرسام وارسمي قلب'
};
const AUDIBLE = 0.01, SILENT = 0.002;

/** Seconds from the start of a clip to its first and last voiced 10 ms. */
function voiced(file) {
  const { rate, pcm } = wav(file), step = rate / 100;
  let first = null, last = 0;
  for (let i = 0; i + step * 2 <= pcm.length / 1; i += step * 2) {
    let sum = 0;
    for (let j = 0; j < step; j++) sum += (pcm.readInt16LE(i + j * 2) / 32768) ** 2;
    if (Math.sqrt(sum / step) > 0.02) { first ??= i / 2 / rate; last = (i / 2 + step) / rate; }
  }
  return { first, last };
}

module.exports = async (s) => {
  s.quiet = true;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-stream-clips-'));
  const items = Object.entries(CLIPS).map(([k, text]) => ({ text, path: path.join(dir, `${k}.wav`) }));
  fs.writeFileSync(path.join(dir, 'request.json'), JSON.stringify(items));
  s.report.fixtureVoice = ps('make-voice.ps1', ['-Request', path.join(dir, 'request.json')]);
  const speech = Object.fromEntries(Object.keys(CLIPS).map((k) => [k, voiced(path.join(dir, `${k}.wav`))]));
  const quiet = path.join(dir, 'silence.wav');
  require('./live').writeWav(quiet, 16000, Buffer.alloc(16000 * 2 * 2));
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${quiet}`, '--autoplay-policy=no-user-gesture-required'];
  const output = path.join(s.data, 'desktop-output');
  const calculators = () => ['ApplicationFrameHost', 'CalculatorApp'].flatMap((n) => JSON.parse(ps('window.ps1', ['-Handles', n]) || '[]'));
  const before = calculators();

  const timeline = () => s.overlay.evaluate(() => window.__log);
  const levels = () => s.overlay.evaluate(() => window.__levels);
  const say = async (k) => {
    await s.overlay.evaluate(([label, data]) => window.__say(label, data), [k, fs.readFileSync(path.join(dir, `${k}.wav`)).toString('base64')]);
    const clip = (await timeline()).findLast((e) => e.type === 'clip' && e.label === k);
    return { start: clip.at + speech[k].first * 1000, end: clip.at + speech[k].last * 1000 };
  };
  const audibleAfter = (at) => until('reply audio', async () => (await levels()).find(([t, v]) => t > at && v > AUDIBLE)?.[0], 30000);
  const hush = (ms = 2500) => until('quiet', async () => { const l = await levels(); const last = l.findLast(([, v]) => v > AUDIBLE); return !last || Date.now() - last[0] > ms; }, 60000);
  const figures = { firstAudioMs: [], bargeToSilenceMs: [] };
  s.report.figures = figures;
  s.report.method = 'Times are taken in the overlay page. First audio: end of speech in the clip to the first 43 ms playback block above the audible level. Silence: start of the spoken stop to the last audible block. Speaker and driver latency are not included.';

  const tell = async (k) => {
    const spoken = await say(k);
    const first = await audibleAfter(spoken.end);
    figures.firstAudioMs.push({ turn: k, ms: Math.round(first - spoken.end) });
    return { spoken, first };
  };
  /** Say «وقفي» over a reply that is playing and measure how fast it stops. */
  const interrupt = async (turn) => {
    await sleep(Math.max(0, turn.first + 2200 - Date.now()));
    assert.ok((await levels()).slice(-12).some(([, v]) => v > AUDIBLE), 'the reply ended before it could be interrupted');
    const spoken = await say('stop');
    await sleep(1600);
    const window = (await levels()).filter(([t]) => t >= spoken.start && t < spoken.start + 1500);
    const last = window.findLast(([, v]) => v > SILENT)?.[0] || spoken.start;
    assert.ok(last - spoken.start < 900, `reply still playing ${Math.round(last - spoken.start)} ms after «وقفي» began`);
    const barge = (await timeline()).find((e) => e.type === 'barge' && e.at >= spoken.start);
    figures.bargeToSilenceMs.push({ ms: Math.round(last - spoken.start), bargeEventMs: barge && Math.round(barge.at - spoken.start) });
    await sleep(3000);
    const later = (await timeline()).filter((e) => e.at > spoken.start + 1500 && e.type === 'transcript' && e.speaker === 'model').map((e) => e.text);
    const audible = (await levels()).filter(([t, v]) => t > spoken.start + 1500 && v > AUDIBLE).length * 1024 / 24000;
    return { saidAfterwards: later, audibleSecondsAfterwards: +audible.toFixed(2) };
  };
  const desktop = async (k, kind, subject) => {
    const old = (await s.state()).task?.id;
    const spoken = await say(k);
    const t = await until(`${k} to finish`, async () => { const x = (await s.state()).task; return x?.id && x.id !== old && ['verified', 'completed', 'blocked'].includes(x.state) && x; }, 60000);
    assert.equal(t.directPlan.kind, kind, `heard as ${t.utterances[0].text}`);
    assert.equal(t.state, 'verified', JSON.stringify(t.verification));
    const first = await audibleAfter(spoken.end);
    figures.firstAudioMs.push({ turn: k, ms: Math.round(first - spoken.end) });
    const answer = await until(`spoken result for ${k}`, async () => {
      const log = (await timeline()).filter((e) => e.at >= spoken.start);
      return log.find((e) => e.type === 'transcript' && e.speaker === 'model' && subject.test(e.text) && /تم|مفتوح|انفتح|جاهز|ظاهر|مرسوم|رسمت|فتحت/.test(e.text))?.text;
    }, 30000);
    assert.doesNotMatch(answer, /ما قدرت|ما أقدر|فشل|تعذر|ما تم|للأسف/);
    return { heard: t.utterances[0].text, said: answer };
  };

  try {
    await s.launch();
    assert.ok((await s.state()).provider.liveAvailable, 'the app reports no Gemini key');
    await s.overlay.evaluate(instrument);
    await s.app.evaluate(() => {
      const Real = globalThis.WebSocket;
      globalThis.__sockets = [];
      globalThis.WebSocket = class extends Real { constructor(...a) { super(...a); globalThis.__sockets.push(this); } };
    });
    const clicked = Date.now();
    await s.invoke('settings:set', { voice: 'on', act: true });
    await s.overlay.getByTestId('live-toggle').click();
    await until('live conversation', async () => { const l = (await s.state()).live; assert.notEqual(l.phase, 'error', `live error: ${l.code}`); return l.phase === 'listening'; }, 20000);
    figures.connectMs = Date.now() - clicked;
    await sleep(800);

    const one = await tell('tell');
    await hush();
    const log = (await timeline()).filter((e) => e.at >= one.spoken.end);
    const chunks = log.filter((e) => e.type === 'audio');
    const lastChunk = chunks.filter((e) => e.at < one.first + 30000).at(-1);
    assert.ok(one.first < lastChunk.at - 500, 'playback started only after the whole reply had arrived');
    s.check('Reply is heard while it is still arriving', { firstAudioMs: figures.firstAudioMs[0].ms, restArrivedForMsAfterFirstSound: lastChunk.at - one.first, chunks: chunks.length });

    s.check('«وقفي» cuts a playing reply', await interrupt(await tell('more')));
    await hush();
    s.check('«وقفي» cuts a second reply on the same session', await interrupt(await tell('tell')));
    await hush();

    s.check('Spoken app request after the barge-ins, result spoken', await desktop('calc', 'open_app', /حاسب/));
    await hush();

    // The socket drops underneath the conversation.
    const sockets = () => s.app.evaluate(() => globalThis.__sockets.length);
    assert.equal(await sockets(), 1, 'the session reconnected between ordinary turns');
    const dropped = Date.now();
    await s.app.evaluate(() => globalThis.__sockets.at(-1).close());
    await until('the reconnecting state', async () => (await timeline()).some((e) => e.at >= dropped && e.type === 'state' && e.phase === 'reconnecting'), 10000);
    await until('listening again', async () => (await s.state()).live.phase === 'listening', 30000);
    figures.reconnectMs = Date.now() - dropped;
    assert.equal(await sockets(), 2);
    await s.overlay.screenshot({ path: path.join(s.out, 'reconnected.png') });
    s.check('A dropped socket is shown, then reconnected', { reconnectMs: figures.reconnectMs });
    await sleep(800);
    s.check('A spoken request runs on the restored conversation', await desktop('paint', 'paint_heart', /قلب|رسام/));
    await hush();
    s.check('«وقفي» still cuts a reply after reconnecting', await interrupt(await tell('more')));

    const all = await timeline();
    assert.equal(all.filter((e) => e.type === 'mic-open').length, 1, 'the microphone was reopened');
    const plays = all.filter((e) => e.type === 'play');
    assert.ok(plays.every((e) => e.contextRate === 24000), 'replies are not played at their own rate');
    // A gap is silence inside a reply: the next chunk was due later than the previous one ended.
    let gaps = 0, joins = 0, widest = 0;
    for (let i = 1; i < plays.length; i++) {
      if (plays[i].at - plays[i - 1].at > 600) continue;
      const gap = plays[i].when - (plays[i - 1].when + plays[i - 1].seconds);
      joins++;
      if (gap > 0.002) { gaps++; widest = Math.max(widest, gap); }
    }
    figures.playback = { chunkJoins: joins, gaps, widestGapMs: Math.round(widest * 1000) };
    s.check('One click, one microphone stream, two sockets (the second after the forced drop)', figures.playback);
    // Teaching is the user's choice only: a whole conversation records and saves nothing.
    const end = await s.state();
    const recordings = path.join(s.data, 'recordings');
    assert.equal(all.filter((e) => e.type === 'skill-recording').length, 0, 'a skill recording started');
    assert.ok(!end.recording && !end.skills.length, 'a recording or skill exists');
    assert.equal(fs.existsSync(recordings) ? fs.readdirSync(recordings).length : 0, 0, 'a recording artifact was written');
    s.check('No skill recording started and nothing was saved', { skills: 0, recordings: 0 });
    await s.overlay.getByTestId('live-toggle').click();
    await until('live to close', async () => (await s.state()).live.phase === 'idle');
  } finally {
    s.report.timeline = await timeline().catch(() => []);
    console.log('  figures', JSON.stringify(figures));
    for (const h of calculators().filter((w) => !before.includes(w))) ps('window.ps1', ['-Close', h]);
    if (fs.existsSync(output)) {
      try { ps('window.ps1', ['-CloseUnder', output]); } catch (e) { console.warn(`  test windows were left open: ${e.message.split('\n')[0]}`); }
    }
    fs.rmSync(dir, { recursive: true, force: true });
  }
};
