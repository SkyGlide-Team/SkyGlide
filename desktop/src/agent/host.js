'use strict';
// The one persistent native process: sees windows, sends input, records demonstrations.
const path = require('node:path');
const { spawn } = require('node:child_process');
const { EventEmitter } = require('node:events');

const DIR = path.join(__dirname, 'native').replace('app.asar' + path.sep, 'app.asar.unpacked' + path.sep);
const fail = (code, detail) => Object.assign(new Error(detail || code), { code });

class NativeHost extends EventEmitter {
  /** @param {{ignore?:()=>number[]}} o process ids whose windows are SkyGlide's own */
  constructor({ ignore = () => [process.pid] } = {}) { super(); this.ignore = ignore; this.calls = new Map(); this.seq = 0; }

  start() {
    this.starting ??= new Promise((resolve, reject) => {
      if (process.platform !== 'win32') { reject(fail('windows_only')); return; }
      const child = this.child = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(DIR, 'host.ps1')], { windowsHide: true });
      let buffer = '', errors = '';
      const timer = setTimeout(() => { child.kill(); reject(fail('native_unavailable', 'the native host did not start')); }, 45000);
      child.stdout.setEncoding('utf8');
      child.stdout.on('data', (d) => {
        buffer += d;
        for (let i = buffer.indexOf('\n'); i >= 0; i = buffer.indexOf('\n')) {
          const line = buffer.slice(0, i).trim();
          buffer = buffer.slice(i + 1);
          let m;
          try { m = JSON.parse(line); } catch { continue; }
          if (m.ready) { clearTimeout(timer); resolve(); } else if (m.event) this.emit('event', m); else this.settle(m);
        }
      });
      child.stderr.on('data', (d) => { errors = (errors + d).slice(-2000); });
      child.stdin.on('error', () => {});
      const gone = (e) => {
        clearTimeout(timer);
        const error = fail('native_unavailable', errors.trim().slice(0, 400) || e?.message);
        reject(error);
        if (this.child !== child) return;
        this.child = this.starting = null; // the next call starts a new one
        for (const c of this.calls.values()) { c.done(); c.reject(error); }
        this.calls.clear();
        this.emit('gone');
      };
      child.on('error', gone);
      child.on('close', gone);
    });
    return this.starting;
  }
  settle(m) {
    const c = this.calls.get(m.id);
    if (!c) return;
    this.calls.delete(m.id);
    c.done();
    if (m.error) c.reject(fail(m.error, m.message)); else c.resolve(m.result);
  }

  /** Abort reaches typing and drags that are already in progress. */
  async call(cmd, args = {}, { signal, timeout = 30000 } = {}) {
    if (signal?.aborted) throw fail('cancelled');
    await this.start();
    if (signal?.aborted) throw fail('cancelled');
    return new Promise((resolve, reject) => {
      const id = ++this.seq, child = this.child;
      const abort = () => child.stdin.write('{"cmd":"cancel"}\n');
      const timer = setTimeout(() => { this.settle({ id, error: 'target_timeout', message: `${cmd} took too long` }); child.kill(); }, timeout);
      this.calls.set(id, { resolve, reject, done: () => { clearTimeout(timer); signal?.removeEventListener('abort', abort); } });
      signal?.addEventListener('abort', abort, { once: true });
      child.stdin.write(`${JSON.stringify({ ...args, id, cmd, ignore: this.ignore() })}\n`);
    });
  }
  close() { const c = this.child; this.child = this.starting = null; if (c) { c.stdin.end(); setTimeout(() => c.kill(), 1500).unref?.(); } }
}
module.exports = { NativeHost };
