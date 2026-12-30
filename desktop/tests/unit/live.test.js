'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { GeminiDuplex } = require('../../src/main/gemini-duplex');
const { allowed } = require('../../src/main/claims');
const { LiveDesktop } = require('../../src/main/live-desktop');
const { SpeechActivity } = require('../../src/main/speech-activity');
const { createDesktop } = require('../../src/direct/desktop');

const pcm = (ms, level) => { const b = Buffer.alloc(ms * 32); for (let i = 0; i < b.length; i += 2) b.writeInt16LE((i & 2 ? 1 : -1) * level, i); return b; };
const flush = () => new Promise((r) => setTimeout(r, 5));

test('replies are heard again after a barge-in although Gemini reuses one stream', () => {
  const out = [];
  const g = new GeminiDuplex({ key: 'k', emit: (e) => out.push(e.type === 'audio' ? e.data : e.type) });
  const audio = (data) => g.receive({ event_type: 'output.audio.append', stream_id: 'out_0', data });
  g.receive({ event_type: 'output.audio.start', stream_id: 'out_0' });
  audio('old');
  g.barge();
  audio('late');
  g.receive({ event_type: 'output.transcript.start', transcript_id: 'u', source: 'user' });
  audio('late2');
  g.receive({ event_type: 'output.transcript.start', transcript_id: 'm', source: 'model' });
  audio('new');
  assert.deepEqual(out, ['audio-start', 'old', 'barge', 'new']);
});

/** A live session with a scripted transcriber and a task manager that records what it is asked. */
function setup(texts, { level = 9000 } = {}) {
  const calls = [];
  const tasks = {
    task: null, loop: Promise.resolve(), n: 0,
    freeze() { if (this.task?.state !== 'running') return false; this.task.state = 'stopped'; calls.push('freeze'); return true; },
    async handleText(text) { calls.push(text); this.task = { id: `t${++this.n}`, directPlan: {}, state: 'running' }; this.loop = new Promise((r) => { this.finish = r; }); return { ok: true }; },
    say(code) { calls.push(`notice:${code}`); return { ok: false, code }; },
    async stop() { calls.push('stop'); if (this.task) this.task.state = 'stopped'; }
  };
  let options;
  const live = new LiveDesktop({
    tasks, settings: () => ({ lang: 'ar', processing: 'local' }), busy: () => false, send: () => {}, onChange: () => {},
    providers: { status: () => ({ liveAvailable: true, enabled: true }), transcribe: async () => { const t = texts.shift(); if (t instanceof Error) throw t; return t; }, createLive: (o) => { options = o; return { start: async () => {}, audio() {}, barge() {}, close() {} }; } }
  });
  const speak = async (heard = true) => { live.audio(pcm(60, 0)); live.audio(pcm(120, level)); const onset = [...calls]; if (heard) options.emit({ type: 'transcript', speaker: 'user', text: 'كلام' }); for (let i = 0; i < 6; i++) live.audio(pcm(100, 0)); await flush(); return onset; };
  return { live, tasks, calls, speak, emit: (e) => options.emit(e), allow: (text) => options.allow(text), tool: (text) => options.command(text, () => true) };
}

test('a spoken stop aborts at the sound, is not run again, and a fresh request still runs', async () => {
  const x = setup(['افتح الوورد واكتب قصيدة', 'وقفي', 'افتح الرسام وارسم قلب']);
  await x.live.start();
  await x.speak();
  assert.equal(x.tasks.task.state, 'running');
  assert.ok((await x.speak()).includes('freeze'), 'the task must stop before any transcript exists');
  x.tasks.finish();
  assert.deepEqual(await x.tool('وقفي'), { status: 'stopped', request: 'وقفي' });
  assert.deepEqual(x.calls.filter((c) => !['freeze', 'stop'].includes(c)), ['افتح الوورد واكتب قصيدة']);
  await x.speak();
  assert.equal(x.tasks.task.id, 't2');
  x.live.stop();
});

test('a late stop call from Gemini cannot stop a request made after it', async () => {
  const x = setup(['وقفي', 'افتح الرسام وارسم قلب']);
  x.tasks.handleText = ((run) => async (text) => (text === 'وقفي' ? { ok: false, code: 'nothing_pending' } : run.call(x.tasks, text)))(x.tasks.handleText);
  await x.live.start();
  await x.speak();
  await x.speak();
  const pending = x.tool('وقفي');
  await flush();
  assert.equal(x.tasks.task.state, 'running');
  assert.ok(!x.calls.includes('stop'));
  x.live.stop();
  await pending;
});

test('Gemini gets the real outcome and file name, without local paths', async () => {
  const x = setup(['افتح الوورد واكتب قصيدة']);
  await x.live.start();
  await x.speak();
  const pending = x.tool('افتح الوورد واكتب قصيدة');
  Object.assign(x.tasks.task, { state: 'verified', directPlan: { kind: 'word_write' }, verification: { detail: 'saved', output: 'C:\\Users\\someone\\out\\poem.docx' } });
  x.tasks.finish();
  const result = await pending;
  assert.equal(result.status, 'verified');
  assert.match(result.message, /^تم بنجاح/);
  assert.equal(result.file, 'poem.docx');
  assert.ok(!JSON.stringify(result).includes('someone'));
  x.live.stop();
});

test('the Start menu is listed once for requests that arrive together', async () => {
  let listed = 0;
  const d = createDesktop({ outputDir: '.', runner: { run: async () => { listed++; await flush(); return { result: [{ name: 'Word', id: 'w' }, { name: 'Paint', id: 'p' }] }; } } });
  await Promise.all([d.warm(), d.plan('افتح الوورد واكتب قصيدة'), d.plan('افتح الرسام وارسم قلب')]);
  assert.equal(listed, 1);
});

test('a quiet microphone still gives a command', async () => {
  const x = setup(['افتحي كروم'], { level: 330 }); // about 0.01 of full scale
  await x.live.start();
  await x.speak();
  assert.deepEqual(x.calls, ['افتحي كروم']);
  x.live.stop();
});

test('speech only Gemini could hear runs through its confirmed transcript, and a stop is immediate', async () => {
  const x = setup([]);
  await x.live.start();
  x.emit({ type: 'transcript', speaker: 'user', text: ' افتحي كروم' });
  assert.deepEqual(x.calls, [], 'conversation alone must not run anything');
  const pending = x.tool('something the model made up');
  await flush();
  assert.deepEqual(x.calls, ['افتحي كروم']);
  x.live.current.localAt = 0;
  x.emit({ type: 'transcript', speaker: 'user', text: ' وقفي' });
  assert.equal(x.tasks.task.state, 'stopped');
  x.tasks.finish();
  assert.deepEqual(await pending, { status: 'interrupted' });
  x.live.stop();
});

test('failures are shown on the overlay and explained to Gemini', async () => {
  const x = setup([Object.assign(new Error('x'), { code: 'provider_error' }), 'افتحي فوتوشوب']);
  await x.live.start();
  await x.speak();
  assert.ok(x.calls.includes('notice:provider_error'));
  assert.equal((await x.tool('x')).status, 'failed');
  x.tasks.handleText = async () => ({ ok: false, code: 'app_not_found' });
  await x.speak();
  assert.match((await x.tool('x')).message, /ما لقيت/);
  x.live.stop();
});

test('steady background noise is not speech', () => {
  let starts = 0;
  const v = new SpeechActivity({ onStart: () => starts++, onUtterance() {} });
  for (let i = 0; i < 50; i++) v.push(pcm(64, 400));
  assert.equal(starts, 0);
});

test('a result is given once, and a call that arrives before its transcript waits for it', async () => {
  const x = setup(['افتحي كروم']);
  await x.live.start();
  await x.speak();
  const first = x.tool('افتحي كروم');
  Object.assign(x.tasks.task, { state: 'verified', directPlan: { kind: 'open_app' } });
  x.tasks.finish();
  assert.equal((await first).status, 'verified');
  x.live.current.localAt = 0;
  const second = x.tool('افتحي المفكرة'); // too quiet for the local detector; the transcript is still on its way
  setTimeout(() => x.emit({ type: 'transcript', speaker: 'user', text: 'افتحي المفكرة' }), 80);
  await new Promise((r) => setTimeout(r, 250));
  assert.deepEqual(x.calls.filter((c) => c.startsWith('افتحي')), ['افتحي كروم', 'افتحي المفكرة']);
  Object.assign(x.tasks.task, { state: 'blocked', verification: { code: 'launch_failed' } });
  x.tasks.finish();
  assert.equal((await second).code, 'launch_failed');
  x.live.stop();
});

test('an interruption reported by the server does not turn a real result into "interrupted"', async () => {
  const sent = [];
  const g = new GeminiDuplex({ key: 'k', emit() {}, command: async () => { g.receive({ event_type: 'output.interrupted' }); return { status: 'verified' }; } });
  g.ready = true;
  g.send = (e) => sent.push(e);
  await g.call({ name: 'desktop_command', call_id: 'c', arguments: { text: 'x' } });
  assert.equal(sent[0].result.status, 'verified');
});

test('a misheard command is tried once more with the transcript Gemini made of the same words', async () => {
  const x = setup(['إفتح حي كرم']);
  const run = x.tasks.handleText;
  x.tasks.handleText = async (text) => (text === 'افتحي كروم.' ? run.call(x.tasks, text) : { ok: false, code: 'app_not_found' });
  await x.live.start();
  x.live.audio(pcm(120, 9000));
  x.emit({ type: 'transcript', speaker: 'user', text: 'افتحي كروم.' });
  for (let i = 0; i < 6; i++) x.live.audio(pcm(100, 0));
  await flush();
  assert.deepEqual(x.calls, ['افتحي كروم.']);
  x.live.stop();
});

test('spoken claims must match the native result', () => {
  const yes = ['انفتح كروم الحين.', 'تم فتح كروم بنجاح.', 'رسمت لك القلب في الرسام', 'المتصفح الحين مفتوح وجاهز قدامك', 'صارت الحاسبة جاهزة قدامك.', 'وصار ظاهر الحين'];
  const no = ['الطلب ما تم، ما حصلت مسار كروم.', 'ما لقيت البرنامج بالجهاز.', 'للأسف ما قدرت أفتحه', 'ما فيه صلاحية', 'قدراتي محددة بالكلام', 'ما تم، صار خطأ في وورد'];
  const neutral = ['أبشر، بفتح لك كروم الحين.', 'تمام، بفتح الرسام وأسوي المطلوب.', 'وش تبغى بعد؟', 'أنا جاهزة'];
  for (const s of yes) assert.deepEqual([allowed(s, 'pending'), allowed(s, 'verified'), allowed(s, 'failed')], [false, true, false], s);
  for (const s of no) assert.deepEqual([allowed(s, 'pending'), allowed(s, 'verified'), allowed(s, 'failed')], [false, false, true], s);
  for (const s of neutral) for (const state of ['pending', 'verified', 'failed']) assert.ok(allowed(s, state), s);
});

test('a contradicting reply is cut before its audio, and the next one plays', () => {
  const out = [];
  let expected = 'verified';
  const g = new GeminiDuplex({ key: 'k', emit: (e) => out.push(e.type === 'audio' ? e.data : e.type), allow: (t) => allowed(t, expected) });
  const say = (id, text, data) => {
    g.receive({ event_type: 'output.transcript.start', transcript_id: id, source: 'model' });
    g.receive({ event_type: 'output.transcript.delta', transcript_id: id, text, transcription_type: 'final' });
    g.receive({ event_type: 'output.audio.append', data });
    g.receive({ event_type: 'output.transcript.stop', transcript_id: id });
  };
  say('a', 'الطلب ما تم', 'lie');
  say('b', 'انفتح كروم', 'truth');
  assert.deepEqual(out, ['barge', 'withheld', 'caption', 'truth', 'transcript']);
});

test('noise that is transcribed as a command runs nothing unless Gemini Live heard words too', async () => {
  const x = setup(['افتح الوورد', 'افتح الوورد']);
  await x.live.start();
  await x.speak(false);
  await new Promise((r) => setTimeout(r, 2700));
  assert.deepEqual(x.calls, ['notice:unknown_request']);
  await x.speak(true);
  assert.ok(x.calls.includes('افتح الوورد'));
  x.live.stop();
});

test('after a verified result Gemini may say so and may not deny it', async () => {
  const x = setup(['افتحي كروم', 'ابحثي في جهازي عن تقرير']);
  await x.live.start();
  assert.equal(x.allow('أهلاً، أنا جاهزة'), true);
  await x.speak();
  assert.equal(x.allow('فتحت لك كروم'), false, 'the task is still running');
  Object.assign(x.tasks.task, { state: 'verified', directPlan: { kind: 'open_app', app: 'Google Chrome' } });
  x.tasks.finish();
  assert.match((await x.tool('x')).message, /Google Chrome/);
  await flush();
  assert.deepEqual([x.allow('تمام، فتحت لك قوقل كروم.'), x.allow('ما قدرت أفتحه')], [true, false]);
  await x.speak();
  Object.assign(x.tasks.task, { state: 'verified', verification: { say: { ar: 'ما لقيت ملفاً بهذا الاسم.', en: 'No file.' } } });
  x.tasks.finish();
  await flush();
  assert.deepEqual([x.allow('ما لقيت الملف'), x.allow('فتحت لك الملف')], [true, false]);
  x.live.stop();
});
