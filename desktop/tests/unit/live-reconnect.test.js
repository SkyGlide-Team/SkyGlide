'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { LiveDesktop } = require('../../src/main/live-desktop');

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** LiveDesktop with sockets that can be dropped, and the states the overlay is told about. */
function dropping(fail = () => null) {
  const sessions = [], seen = [];
  const live = new LiveDesktop({
    tasks: { task: null, loop: Promise.resolve(), freeze: () => false }, settings: () => ({ lang: 'ar', processing: 'local' }), busy: () => false, onChange: () => {},
    send: (e) => seen.push(e.type === 'state' ? [e.phase, e.code].filter(Boolean).join(':') : e.type),
    providers: {
      status: () => ({ liveAvailable: true, enabled: true }),
      createLive: (o) => {
        const n = sessions.length;
        const s = { emit: o.emit, closed: false, async start() { const code = fail(n); if (code) throw Object.assign(new Error(code), { code }); }, audio() {}, barge() {}, close() { this.closed = true; } };
        sessions.push(s);
        return s;
      }
    }
  });
  live.retryMs = [1, 1, 1];
  return { live, sessions, seen };
}

test('a dropped socket reconnects and the conversation goes on', async () => {
  const x = dropping();
  await x.live.start();
  x.sessions[0].emit({ type: 'closed', code: 'live_closed' });
  assert.equal(x.live.state.phase, 'reconnecting');
  await wait(60);
  assert.equal(x.sessions.length, 2);
  assert.deepEqual(x.seen, ['connecting', 'listening', 'barge', 'reconnecting', 'listening']);
  x.sessions[0].emit({ type: 'closed', code: 'live_closed' }); // the old socket has no say any more
  assert.equal(x.live.state.phase, 'listening');
  x.live.stop();
});

test('an error that retrying cannot fix ends the conversation at once', async () => {
  const x = dropping();
  await x.live.start();
  x.sessions[0].emit({ type: 'closed', code: 'live_quota' });
  assert.deepEqual(x.live.state, { phase: 'error', code: 'live_quota' });
  assert.equal(x.sessions.length, 1);
});

test('retries are bounded and end with the reason', async () => {
  const x = dropping((n) => (n > 0 ? 'live_connection' : null));
  await x.live.start();
  x.sessions[0].emit({ type: 'closed' });
  await wait(200);
  assert.deepEqual(x.live.state, { phase: 'error', code: 'live_connection' });
  assert.equal(x.sessions.length, 4);
});

test('no reconnect after the user ends the conversation', async () => {
  const x = dropping();
  await x.live.start();
  x.sessions[0].emit({ type: 'closed', code: 'live_closed' });
  x.live.stop();
  await wait(60);
  assert.equal(x.sessions.length, 1);
  assert.equal(x.live.state.phase, 'idle');
});
