'use strict';
// The connection state machine with a fake socket. Nothing here talks to Gemini.
const test = require('node:test');
const assert = require('node:assert/strict');
const { GeminiDuplex } = require('../../src/main/gemini-duplex');
const { LiveDesktop } = require('../../src/main/live-desktop');
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

class Socket extends EventTarget {
  static all = [];
  constructor(url, o) { super(); Object.assign(this, { url, headers: o.headers, readyState: 0, bufferedAmount: 0, sent: [] }); Socket.all.push(this); }
  open() { this.readyState = 1; this.dispatchEvent(new Event('open')); }
  say(o) { this.dispatchEvent(Object.assign(new Event('message'), { data: JSON.stringify(o) })); }
  drop(reason = '') { this.readyState = 3; this.dispatchEvent(Object.assign(new Event('close'), { code: 1006, reason })); }
  refuse() { this.readyState = 3; this.dispatchEvent(new Event('error')); }
  send(d) { this.sent.push(JSON.parse(d)); }
  close() { this.readyState = 3; }
}
function setup({ diagnose = async () => null, consent = () => true, mayAct = () => true, timeout = 60 } = {}) {
  Socket.all = [];
  const seen = [], said = [], notes = [];
  const tasks = { task: null, loop: Promise.resolve(), freeze: () => false, say: (c) => notes.push(c), handleText: async (t) => { said.push(t); return { ok: false, code: 'unknown_request' }; }, stop: async () => said.push('STOP') };
  const live = new LiveDesktop({
    consent, mayAct, tasks, settings: () => ({ lang: 'ar', processing: 'local' }), busy: () => false, onChange: () => {},
    send: (e) => { if (e.type === 'state') seen.push([e.phase, e.code].filter(Boolean).join(':')); },
    providers: { status: () => ({ liveAvailable: true, enabled: false }), diagnose, createLive: (o) => new GeminiDuplex({ ...o, key: 'secret', timeout, Socket }) }
  });
  live.retryMs = [1, 1];
  return { live, seen, said, notes, last: () => Socket.all.at(-1) };
}
const connected = async (x) => { const p = x.live.start(); await wait(1); x.last().open(); x.last().say({ event_type: 'interaction.created' }); return p; };

test('no microphone audio and no connection without voice permission', async () => {
  const x = setup({ consent: () => false });
  assert.deepEqual(await x.live.start(), { ok: false, code: 'voice_off' });
  assert.equal(Socket.all.length, 0);
});
test('listening begins only after the server confirms, with the documented request', async () => {
  const x = setup();
  const p = x.live.start(); await wait(1);
  x.last().open();
  x.live.audio(new Uint8Array(320));
  assert.equal(x.live.state.phase, 'connecting');
  assert.equal(x.last().sent.length, 1, 'audio was sent before the session existed');
  const first = x.last().sent[0];
  assert.equal(first.event_type, 'interaction.create');
  assert.equal(first.model, 'gemini-live-1');
  assert.equal(first.store, false);
  assert.equal(x.last().headers['x-goog-api-key'], 'secret');
  assert.doesNotMatch(x.last().url, /secret/);
  x.last().say({ event_type: 'interaction.created' });
  assert.equal((await p).ok, true);
  assert.deepEqual(x.seen, ['connecting', 'listening']);
  x.live.stop();
});
test('a server that never answers times out, and the user can try again', async () => {
  const x = setup();
  const p = x.live.start(); await wait(1); x.last().open();
  assert.equal((await p).code, 'live_timeout');
  assert.equal(x.live.state.phase, 'error');
  assert.equal((await connected(x)).ok, true);
  x.live.stop();
});
test('refusals are explained: key, permission, model, quota, network', async () => {
  for (const code of ['live_access', 'live_permission', 'live_model', 'live_quota', 'live_network']) {
    const x = setup({ diagnose: async () => code });
    const p = x.live.start(); await wait(1); x.last().refuse();
    assert.equal((await p).code, code);
    assert.deepEqual(x.seen, ['connecting', `error:${code}`]);
  }
});
test('errors the server names are used as they are, before and during a conversation', async () => {
  for (const [name, code] of [['rate_limit_exceeded', 'live_quota'], ['quota_exceeded', 'live_quota'], ['too_many_requests', 'live_quota'], ['PERMISSION_DENIED', 'live_permission'], ['UNAUTHENTICATED', 'live_access'], ['NOT_FOUND', 'live_model'], ['INVALID_ARGUMENT', 'live_provider']]) {
    const x = setup();
    const p = x.live.start(); await wait(1); x.last().open(); x.last().say({ event_type: 'error', error: { code: name, message: 'x' } });
    assert.equal((await p).code, code, name);
  }
  const y = setup();
  await connected(y);
  y.last().say({ event_type: 'error', error: { code: 'quota_exceeded' } });
  await wait(20);
  assert.equal(y.live.state.code, 'live_quota');
  assert.equal(Socket.all.length, 1, 'retried although it cannot help');
});
test('cancel while connecting ends at once and a late answer changes nothing', async () => {
  const x = setup({ timeout: 5000 });
  const p = x.live.start(); await wait(1); x.last().open();
  const at = Date.now();
  x.live.stop();
  assert.equal((await p).ok, false);
  assert.ok(Date.now() - at < 200);
  x.last().say({ event_type: 'interaction.created' });
  assert.equal(x.live.state.phase, 'idle');
});
test('after a lost connection the conversation continues with what was said', async () => {
  const x = setup();
  await connected(x);
  const say = (source, text) => { x.last().say({ event_type: 'output.transcript.start', transcript_id: text, source }); x.last().say({ event_type: 'output.transcript.delta', transcript_id: text, text, transcription_type: 'final' }); x.last().say({ event_type: 'output.transcript.stop', transcript_id: text }); };
  say('model', 'هلا فيك');
  x.last().drop();
  await wait(20);
  assert.equal(Socket.all.length, 2);
  x.last().open(); x.last().say({ event_type: 'interaction.created' });
  await wait(5);
  assert.deepEqual(x.seen, ['connecting', 'listening', 'reconnecting', 'listening']);
  assert.match(x.last().sent[0].system_instruction, /model: هلا فيك/);
  x.live.stop();
});
test('when reconnecting keeps failing the reason is shown', async () => {
  const x = setup({ diagnose: async () => 'live_network' });
  await connected(x);
  const timer = setInterval(() => { if (x.last().readyState === 0) x.last().refuse(); }, 1);
  x.last().drop();
  await wait(120); clearInterval(timer);
  assert.deepEqual([x.live.state.phase, x.live.state.code], ['error', 'live_network']);
});
test('talking without permission to act runs nothing and says why', async () => {
  const x = setup({ mayAct: () => false });
  await connected(x);
  x.live.missed(x.live.current, 'افتحي كروم');
  const answer = await x.live.toolResult(x.live.current, 'افتحي كروم', () => true);
  assert.equal(answer.code, 'agent_act_off');
  assert.deepEqual(x.said, []);
  assert.deepEqual(x.notes, ['agent_act_off']);
  x.live.stop();
});

const { wavFromPcm } = require('../../src/main/speech-activity');
function speaking(words) {
  const x = setup();
  const clips = [];
  x.live.providers.transcribe = async (wav, { signal }) => { clips.push(wav.length); await wait(15); if (signal.aborted) throw new Error('aborted'); return words(wav.length); };
  x.live.confirmed = async () => true;
  return { ...x, clips };
}
const part = (ms) => wavFromPcm(Buffer.alloc(ms * 32));

test('a pause inside a sentence does not lose its first half', async () => {
  const x = speaking((n) => (n > 44 + 1500 * 32 ? 'اكتبي في الخلية دي واحد تقرير يناير' : 'تقرير يناير'));
  await connected(x);
  const job = x.live.current;
  x.live.onset(job); x.live.heard(job, part(1000));
  await wait(3); // the second half begins while the first is still being transcribed
  x.live.onset(job); await x.live.heard(job, part(900));
  assert.deepEqual(x.said, ['اكتبي في الخلية دي واحد تقرير يناير']);
  // What was acted on is finished: the next sentence stands alone.
  x.live.onset(job); await x.live.heard(job, part(900));
  assert.equal(x.said[1], 'تقرير يناير');
  x.live.stop();
});
test('a stop after a pause stops, and does not become part of the request', async () => {
  const x = speaking(() => 'اكتبي تقرير طويل وقفي');
  await connected(x);
  const job = x.live.current;
  x.live.onset(job); x.live.heard(job, part(1000));
  await wait(3);
  x.live.onset(job); await x.live.heard(job, part(400));
  assert.deepEqual(x.said, ['وقفي']);
  x.live.stop();
});
test('a saved method that was named is started even if Gemini only talks', async () => {
  const x = speaking(() => 'نفذي مهارة كشف مبيعات الشهر');
  Object.assign(x.live.tasks, { liveBlocked: () => null, pending: () => false, asksForMethod: () => ({ sure: true }) });
  await connected(x);
  const job = x.live.current;
  x.live.onset(job); job.replied = job.turn;
  await x.live.heard(job, part(900));
  assert.deepEqual(x.said, ['نفذي مهارة كشف مبيعات الشهر']);
  x.live.stop();
});
test('small talk starts nothing on the computer; a request does as soon as Gemini calls', async () => {
  const x = speaking(() => 'كيف حالك اليوم');
  x.live.tasks.liveBlocked = () => null; x.live.tasks.pending = () => false;
  await connected(x);
  const job = x.live.current;
  x.live.onset(job); job.replied = job.turn;
  await x.live.heard(job, part(900));
  assert.deepEqual(x.said, []);
  x.live.onset(job);
  const at = Date.now(), done = x.live.heard(job, part(900));
  await wait(30); x.live.toolResult(job, 'x', () => true);
  await done;
  assert.equal(x.said.length, 1);
  assert.ok(Date.now() - at < 1000);
  x.live.stop();
});

test('a question about past work is answered aloud; a request still may not be claimed done early', async () => {
  const x = setup(), heard = [];
  const send = x.live.send; x.live.send = (e) => { heard.push(e); send(e); };
  await connected(x);
  const job = x.live.current;
  const line = (source, text) => { const transcript_id = Math.random(); x.last().say({ event_type: 'output.transcript.start', transcript_id, source }); x.last().say({ event_type: 'output.transcript.delta', transcript_id, text, transcription_type: 'final' }); x.last().say({ event_type: 'output.transcript.stop', transcript_id }); };
  x.live.onset(job);
  line('user', 'وش آخر شي كتبتيه في الجدول؟');
  line('model', 'كتبت تقرير فبراير');
  assert.ok(heard.some((e) => e.type === 'transcript' && e.speaker === 'model'));
  assert.equal(job.replied, job.turn);
  x.live.onset(job); heard.length = 0;
  line('user', 'اكتبي تقرير مارس');
  line('model', 'كتبت تقرير مارس');
  assert.ok(!heard.some((e) => e.type === 'transcript' && e.speaker === 'model'), 'an early claim was played');
  x.live.stop();
});
test('the tail of an interrupted reply is not taken as an answer to the next sentence', async () => {
  const x = setup();
  await connected(x);
  const job = x.live.current;
  x.last().say({ event_type: 'output.transcript.start', transcript_id: 1, source: 'model' });
  x.last().say({ event_type: 'output.transcript.delta', transcript_id: 1, text: 'الرياض', transcription_type: 'final' });
  x.live.onset(job);
  x.last().say({ event_type: 'output.transcript.stop', transcript_id: 1 });
  assert.notEqual(job.replied, job.turn);
  x.live.stop();
});
