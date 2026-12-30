'use strict';
// Spoken Arabic -> overlay mic button -> real Gemini Live -> real Word and Paint, then a spoken stop.
// The first clip is Chromium's virtual microphone file. Later clips are mixed into that same
// microphone stream when the scenario reaches them. Nothing else is replaced: the capture code,
// provider, router, desktop engine and playback are the app's own. The script never reads .env.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { until, sleep, ROOT } = require('./harness');
const { docxParagraphs, inspectHeartPng } = require('../../src/direct/files');
const { parse } = require('../../src/core/intent');

const CLIPS = { word: 'افتح الوورد واكتب قصيدة بالعربي', paint: 'افتح الرسام وارسم قلب', stop: 'وقفي' };
const LEAD_SECONDS = 9; // silence before the first clip, while the socket opens
const ps = (file, args) => execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, 'fixtures', file), ...args], { encoding: 'utf8', timeout: 40000, windowsHide: true }).trim();
const running = (name) => execFileSync('tasklist', ['/FI', `IMAGENAME eq ${name}`, '/NH'], { encoding: 'utf8' }).toLowerCase().includes(name.toLowerCase());

function wav(file) {
  const b = fs.readFileSync(file);
  let rate, channels;
  for (let at = 12; at + 8 <= b.length;) {
    const id = b.toString('ascii', at, at + 4), size = b.readUInt32LE(at + 4);
    if (id === 'fmt ') { channels = b.readUInt16LE(at + 10); rate = b.readUInt32LE(at + 12); }
    if (id === 'data') { assert.equal(channels, 1); return { rate, pcm: b.subarray(at + 8, Math.min(b.length, at + 8 + size)) }; }
    at += 8 + size + (size % 2);
  }
  throw new Error('bad WAV');
}
function writeWav(file, rate, pcm) {
  const h = Buffer.alloc(44);
  h.write('RIFF'); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVEfmt ', 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  fs.writeFileSync(file, Buffer.concat([h, pcm]));
}

/** Runs in the overlay page: adds clips to the mic stream and measures what is actually played. */
function instrument() {
  const log = window.__log = [], heard = window.__heard = [], levels = window.__levels = [];
  const note = (type, data) => log.push({ at: Date.now(), type, ...data });
  const real = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  const start = AudioBufferSourceNode.prototype.start, stop = AudioBufferSourceNode.prototype.stop, connect = AudioNode.prototype.connect;
  navigator.mediaDevices.getUserMedia = async () => {
    const device = await real({ audio: { echoCancellation: false, autoGainControl: false, noiseSuppression: false } });
    const c = new AudioContext(), out = c.createMediaStreamDestination();
    connect.call(c.createMediaStreamSource(device), out);
    window.__say = async (label, base64) => {
      const buffer = await c.decodeAudioData(Uint8Array.from(atob(base64), (x) => x.charCodeAt(0)).buffer);
      const node = c.createBufferSource(); node.buffer = buffer; connect.call(node, out);
      note('clip', { label, seconds: buffer.duration }); start.call(node);
    };
    note('mic-open', { device: device.getAudioTracks()[0].label });
    return out.stream;
  };
  const meters = new WeakMap();
  AudioNode.prototype.connect = function (to, ...rest) {
    if (this instanceof AudioBufferSourceNode && to instanceof AudioDestinationNode) {
      let meter = meters.get(to);
      if (!meter) {
        meter = to.context.createScriptProcessor(1024, 1, 1);
        meter.onaudioprocess = ({ inputBuffer }) => { const d = inputBuffer.getChannelData(0); levels.push([Date.now(), Math.sqrt(d.reduce((n, v) => n + v * v, 0) / d.length)]); };
        connect.call(meter, to); meters.set(to, meter);
      }
      connect.call(this, meter);
    }
    return connect.call(this, to, ...rest);
  };
  AudioBufferSourceNode.prototype.start = function (...a) {
    const d = this.buffer.getChannelData(0);
    heard.push(Array.from(d, (v) => Math.round(v * 32767)));
    note('play', { seconds: this.buffer.duration, rate: this.buffer.sampleRate, when: a[0], contextRate: this.context.sampleRate });
    return start.apply(this, a);
  };
  AudioBufferSourceNode.prototype.stop = function (...a) { note('play-stop'); return stop.apply(this, a); };
  // Input the script did not send would end or restart the conversation: keep a record of it.
  addEventListener('click', (e) => note('input', { click: e.target.closest('[data-testid]')?.dataset.testid || e.target.tagName }), true);
  addEventListener('keydown', (e) => note('input', { key: e.ctrlKey || e.altKey ? `modifier+${e.code}` : e.code === 'Escape' ? 'Escape' : 'other' }), true);
  window.sky.on('live-toggle', () => note('input', { hotkey: 'live-toggle' }));
  let last = '';
  window.sky.on('live-event', (e) => {
    if (e.type === 'audio') note('audio', { bytes: Math.floor(e.data.length * 3 / 4) });
    else if (e.type !== 'caption') note(e.type, { phase: e.phase, code: e.code, speaker: e.speaker, text: e.text });
  });
  window.sky.on('state', ({ task, recording }) => {
    if (recording) note('skill-recording', { id: recording.id });
    const now = task?.id && `${task.id} ${task.state}`;
    if (now && now !== last) { last = now; note('task', { id: task.id, state: task.state }); }
  });
}

module.exports = async (s) => {
  s.quiet = true;
  const clipDir = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-live-clips-'));
  const items = Object.entries(CLIPS).map(([k, text]) => ({ text, path: path.join(clipDir, `${k}.wav`) }));
  fs.writeFileSync(path.join(clipDir, 'request.json'), JSON.stringify(items));
  s.report.fixtureVoice = ps('make-voice.ps1', ['-Request', path.join(clipDir, 'request.json')]);
  const first = wav(path.join(clipDir, 'word.wav'));
  const lead = path.join(clipDir, 'device.wav');
  writeWav(lead, first.rate, Buffer.concat([Buffer.alloc(first.rate * 2 * LEAD_SECONDS), first.pcm, Buffer.alloc(first.rate * 2)]));
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${lead}%noloop`, '--autoplay-policy=no-user-gesture-required'];
  s.report.path = 'Arabic TTS clips through a virtual microphone; real Gemini Live, Word and Paint; temporary profile';
  const wordWasRunning = running('WINWORD.EXE');
  const output = path.join(s.data, 'desktop-output');
  const files = (ext) => (fs.existsSync(output) ? fs.readdirSync(output).filter((f) => f.endsWith(ext)) : []);
  const timeline = () => s.overlay.evaluate(() => window.__log);
  const say = (k) => s.overlay.evaluate(([label, data]) => window.__say(label, data), [k, fs.readFileSync(path.join(clipDir, `${k}.wav`)).toString('base64')]);
  const FINAL = ['verified', 'completed', 'blocked', 'stopped'];
  const nextTask = (old, ms = 45000) => until('a new task', async () => { const t = (await s.state()).task; return t?.id && t.id !== old && t; }, ms);
  const ended = (id, ms) => until('task to end', async () => { const t = (await s.state()).task; return t?.id === id && FINAL.includes(t.state) && t; }, ms);
  const window = (file, shot) => JSON.parse(ps('window.ps1', ['-Contains', path.parse(file).name, '-Out', path.join(s.out, shot)]));
  const save = async () => {
    s.report.timeline = await timeline().catch(() => []);
    const heard = (await s.overlay.evaluate(() => window.__heard).catch(() => [])).flat();
    if (heard.length) writeWav(path.join(s.out, 'gemini-reply.wav'), 24000, Buffer.from(Int16Array.from(heard).buffer));
  };

  try {
    await s.launch();
    const { provider } = await s.state();
    assert.ok(provider.liveAvailable, 'the app reports no Gemini key');
    await s.overlay.evaluate(instrument);
    const t0 = Date.now();
    await s.invoke('settings:set', { voice: 'on', act: true });
    await s.overlay.getByTestId('live-toggle').click();
    await until('live conversation', async () => { const l = (await s.state()).live; assert.notEqual(l.phase, 'error', `live error: ${l.code}`); return l.phase === 'listening'; }, 20000);
    s.check('Overlay mic opened a Gemini Live conversation', { connectMs: Date.now() - t0 });
    assert.ok(Date.now() - t0 < LEAD_SECONDS * 1000, 'connection took longer than the silent lead');

    // 1. Word
    let t = await nextTask(null);
    assert.equal(t.utterances[0].source, 'voice');
    assert.equal(t.directPlan.kind, 'word_write');
    t = await ended(t.id, 60000);
    assert.equal(t.state, 'verified', JSON.stringify(t.verification));
    const doc = t.verification.output;
    fs.copyFileSync(doc, path.join(s.out, 'poem.docx'));
    const lines = docxParagraphs(fs.readFileSync(doc)).filter(Boolean);
    assert.ok(lines.length >= 3 && lines.every((l) => /[\u0600-\u06FF]/.test(l)), 'not an Arabic poem');
    const word = window(doc, 'word.png');
    assert.equal(word?.process, 'WINWORD');
    s.check('1. Spoken Arabic opened Word and saved the poem', { transcript: t.utterances[0].text, plan: t.directPlan.kind, detail: t.verification.detail, window: word, lines });
    // Only a reply given after the desktop answered counts, and it must state success.
    const reply = async (since, what, subject) => until(what, async () => {
      const log = (await timeline()).filter((e) => e.at >= since);
      const answered = log.find((e) => e.type === 'tool' && e.phase === 'answered');
      if (!answered) return false;
      assert.equal(answered.code, 'verified');
      const said = log.find((e) => e.type === 'transcript' && e.speaker === 'model' && e.at > answered.at && subject.test(e.text) && !/بفتح|بجهز|بكتب|برسم/.test(e.text));
      if (!said) return false;
      assert.doesNotMatch(said.text, /ما قدرت|ما أقدر|فشل|تعذر|ما تم|مو مثبت|مو موجود|للأسف/);
      return await s.overlay.evaluate(([a, b]) => window.__levels.some(([at, x]) => at > a && at < b && x > 0.01), [answered.at, said.at + 500]) && said.text;
    }, 25000);
    s.check('1. Gemini answered aloud in Arabic', { said: await reply(Date.parse(t.createdAt), 'spoken reply about Word', /قصيد|وورد/) });

    // 2. Paint, same conversation
    await sleep(1500);
    await say('paint');
    let p = await nextTask(t.id);
    assert.equal(p.directPlan.kind, 'paint_heart');
    assert.ok((await timeline()).some((e) => e.type === 'tool' && e.phase === 'called'), 'Gemini never called the desktop tool');
    p = await ended(p.id, 50000);
    assert.equal(p.state, 'verified', JSON.stringify(p.verification));
    const png = p.verification.output;
    fs.copyFileSync(png, path.join(s.out, 'heart.png'));
    const paint = window(png, 'paint.png');
    assert.equal(paint?.process, 'mspaint');
    assert.ok(paint.heartRedPixels > 2000, 'no heart visible in the Paint window');
    s.check('2. Spoken Arabic put a heart in Paint', { transcript: p.utterances[0].text, madeBy: 'SkyGlide wrote a PNG and opened it in Paint; it was not drawn with Paint tools', pixels: inspectHeartPng(fs.readFileSync(png)), window: paint });
    s.check('2. Gemini answered aloud in Arabic', { said: await reply(Date.parse(p.createdAt), 'spoken reply about Paint', /قلب|رسام/) });

    // 3. Spoken stop during a running task, while a reply is playing
    await sleep(1500);
    const docsBefore = files('.docx');
    await say('word');
    const b = await nextTask(p.id);
    assert.equal(b.directPlan.kind, 'word_write');
    await until('a reply playing while the task runs', async () => {
      const now = (await s.state()).task;
      assert.ok(!FINAL.includes(now.state), `task ended (${now.state}) before any reply played`);
      return s.overlay.evaluate(() => window.__levels.slice(-4).filter(([, v]) => v > 0.01).length >= 3);
    }, 60000);
    const beforeStop = (await s.state()).task;
    await say('stop');
    const stopped = await ended(b.id, 20000);
    assert.equal(stopped.state, 'stopped');
    const reason = stopped.journal.find((e) => e.type === 'stop_requested')?.reason;
    assert.equal(reason, 'input', 'the stop came from a click or shortcut, not from speech');
    await sleep(9000); // late transcripts, tool calls and queued audio would arrive here
    const log = await timeline();
    const clip = log.findLast((e) => e.type === 'clip' && e.label === 'stop');
    const barge = log.find((e) => e.at >= clip.at && e.type === 'barge');
    const levels = await s.overlay.evaluate(() => window.__levels);
    const silent = levels.filter(([at]) => at > barge.at + 200 && at < barge.at + 900);
    const heardStop = await until('the transcript of the stop word', async () => { const all = (await timeline()).filter((e) => e.at > clip.at && e.type === 'transcript' && e.speaker === 'user'); return all.length > 1 && { text: all.at(-1).text, all: all.map((e) => e.text) }; }, 15000);
    const after = (await s.state()).task;
    const steps = after.trace.filter((x) => Date.parse(x.at) > barge.at && x.status === 'active').map((x) => x.name);
    assert.equal(parse(heardStop.text).kind, 'stop', `stop was heard as: ${heardStop.text}`);
    assert.ok(silent.length && silent.every(([, v]) => v < 0.002), 'reply audio kept playing after the barge-in');
    assert.deepEqual(steps, [], 'a desktop step started after the barge-in');
    assert.deepEqual(files('.docx'), docsBefore, 'the stopped task saved a document');
    assert.equal(after.id, b.id, 'another task was launched after the stop');
    s.check('3. Spoken «وقفي» stopped playback and the task', {
      transcripts: heardStop.all, stateBefore: beforeStop.state, stepsBefore: beforeStop.trace.filter((x) => x.status === 'done').map((x) => x.name),
      stopReason: reason, clipToBargeMs: barge.at - clip.at, bargeToStoppedMs: log.find((e) => e.type === 'task' && e.id === b.id && e.state === 'stopped').at - barge.at,
      peakLevelBefore: Math.max(...levels.filter(([at]) => at > barge.at - 1500 && at < barge.at).map(([, v]) => v)), peakLevelAfter: Math.max(...silent.map(([, v]) => v)),
      stepsStartedAfter: steps, newDocuments: 0, quietSeconds: 9
    });

    // 4. The conversation is still usable
    await say('paint');
    const again = await ended((await nextTask(b.id)).id, 50000);
    assert.equal(again.state, 'verified', JSON.stringify(again.verification));
    s.check('3. A later spoken request still runs', { transcript: again.utterances[0].text, detail: again.verification.detail });
    await s.overlay.getByTestId('live-toggle').click();
    await until('live to close', async () => (await s.state()).live.phase === 'idle');
  } finally {
    await save();
    if (!process.env.SKYGLIDE_KEEP_WINDOWS && fs.existsSync(output)) {
      try { s.report.wordAtEnd = JSON.parse(ps('window.ps1', ['-CloseUnder', output, ...(wordWasRunning ? [] : ['-NoWordBefore'])])); } catch (e) { console.warn(`  test windows were left open: ${e.message.split('\n')[0]}`); }
    }
    fs.rmSync(clipDir, { recursive: true, force: true });
  }
};
Object.assign(module.exports, { instrument, ps, wav, writeWav });
