'use strict';
// The real app, its island and its audio code, with a virtual microphone and a LOCAL STAND-IN for Gemini.
// Regression evidence for permissions and the connection life cycle only. It uses no mouse input.
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { liveServer } = require('./fixtures/live-server');

module.exports = async (s) => {
  const g = await liveServer();
  s.switches = ['--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'];
  Object.assign(s.env, { SKYGLIDE_ENV_FILE: 'none', SKYGLIDE_TEST_GEMINI: g.url, GEMINI_API_KEY: 'not-a-key', OPENAI_API_KEY: '', SKYGLIDE_VOICE_ENABLED: '' });
  s.report.provider = 'LOCAL STAND-IN, not Gemini';
  const id = (x) => s.overlay.getByTestId(x), status = { getAttribute: (a) => id('live-status').getAttribute(a) };
  const activity = (want, ms = 8000) => until(`island to show ${want}`, async () => (await status.getAttribute('data-activity')) === want, ms);
  const code = () => status.getAttribute('data-code');
  try {
    await s.launch();
    await id('live-toggle').click();
    await id('permissions').waitFor();
    await sleep(400);
    assert.equal(g.connections, 0);
    assert.equal((await s.state()).settings.voice, 'off');
    await s.shot('permissions');
    await id('perm-cancel').click();
    await sleep(300);
    assert.deepEqual([g.connections, (await s.state()).settings.voice], [0, 'off']);
    s.check('The first press asks for permission. Declining connects to nothing', { connections: 0 });

    g.mode = 'silent';
    await id('live-toggle').click();
    assert.equal(await id('perm-act').isChecked(), false);
    await id('perm-save').click();
    await activity('connecting');
    await s.shot('connecting');
    await until('a connection', () => g.connections === 1);
    await id('live-toggle').click();
    await activity('idle', 2000);
    s.check('Voice alone was allowed, and cancelling while connecting is immediate', { settings: (({ voice, act, sight }) => ({ voice, act, sight }))((await s.state()).settings) });

    const at = Date.now();
    await id('live-toggle').click();
    await activity('error', 25000);
    assert.equal(await code(), 'live_timeout');
    await s.shot('timed-out');
    s.check('A server that never answers ends in an explained error with a retry button', { ms: Date.now() - at });

    g.mode = 'refuse'; g.model = 403;
    await id('live-retry').click();
    await until('the refusal', async () => (await code()) === 'live_permission', 9000);
    s.check('A refused key permission is named', { code: await code() });

    g.mode = 'answer'; g.model = 200;
    await id('live-retry').click();
    await activity('listening');
    const heard = g.audio;
    await until('microphone audio at the server', () => g.audio > heard + 20 && g.loud > 0);
    await s.shot('listening');
    s.check('Connected and listening; microphone audio arrives continuously', { chunks: g.audio });

    g.send({ event_type: 'output.audio.start', stream_id: 'a' });
    const tone = Buffer.alloc(24000); for (let i = 0; i < 12000; i++) tone.writeInt16LE(Math.round(900 * Math.sin(i / 9)), i * 2);
    for (let i = 0; i < 6; i++) g.send({ event_type: 'output.audio.append', stream_id: 'a', data: tone.toString('base64') });
    await activity('speaking');
    g.send({ event_type: 'output.interrupted' });
    await activity('interrupted', 2000);
    await activity('listening', 4000);
    s.check('Reply audio is played, and an interruption silences it', {});

    // Speech without permission to act, then with it. The words arrive as the server's own transcript.
    const ask = async (text) => { const n = g.events.length; g.transcript('user', text); g.send({ event_type: 'function_call', call_id: `c${n}`, name: 'desktop_command', arguments: { text } }); return (await until('an answer for the voice', () => g.events.slice(n).find((e) => e.event_type === 'function_result'), 20000)).result; };
    await sleep(4200); // past any sound the virtual microphone made
    const denied = await ask('كم مجموع المبيعات في الورقة');
    assert.equal(g.thinks.length, 0);
    s.check('Without permission to act, a spoken request runs nothing', { denied });

    g.socket.destroy();
    await activity('reconnecting', 3000);
    await activity('listening', 9000);
    s.check('A dropped connection is renewed in the same conversation', { connections: g.connections });

    await id('overlay-permissions').click();
    await id('perm-revoke').click();
    await activity('idle', 2000);
    const after = (await s.state()).settings, count = g.audio;
    await sleep(600);
    assert.deepEqual([after.voice, after.act, after.sight, g.audio - count], ['off', false, 'off', 0]);
    s.check('Withdrawing permissions ends the conversation and the audio at once', {});
  } finally { g.close(); }
};
