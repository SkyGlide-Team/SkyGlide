'use strict';
// Runs one of the fixed scripts in ./ps. Scripts ask before every action ("gate"); the
// answer is "stop" once the signal is aborted. User text travels only inside a JSON
// request file and is never part of a command line or script.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');

const fail = (code, detail) => Object.assign(new Error(detail || code), { code });
const SCRIPTS = new Set(['catalog', 'launch', 'open-file', 'word', 'search-web', 'reveal']);
const DIR = path.join(__dirname, 'ps').replace('app.asar' + path.sep, 'app.asar.unpacked' + path.sep);

async function run(script, request, { signal, onGate, onDone, timeout = 60000 } = {}) {
  if (!SCRIPTS.has(script)) throw fail('unknown_script');
  if (process.platform !== 'win32') throw fail('windows_only');
  const temp = await fs.promises.mkdtemp(path.join(os.tmpdir(), 'skyglide-direct-'));
  const file = path.join(temp, 'request.json');
  await fs.promises.writeFile(file, JSON.stringify(request || {}), 'utf8');
  try {
    return await new Promise((resolve, reject) => {
      const child = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(DIR, `${script}.ps1`), '-Request', file], { windowsHide: true });
      let buffer = '', errors = '', result, stopped = false, failure = null, timer;
      const arm = () => { clearTimeout(timer); timer = setTimeout(() => { failure = fail('target_timeout'); child.kill(); }, timeout); };
      const line = (text) => {
        let msg;
        try { msg = JSON.parse(text); } catch { return; }
        arm();
        if (msg.gate) {
          const go = !signal?.aborted;
          if (go) onGate?.(msg.gate);
          child.stdin.write(go ? 'go\n' : 'stop\n');
        } else if (msg.done) onDone?.(msg.done, msg);
        else if (msg.stopped) stopped = true;
        else if (msg.error) failure = fail(msg.error, msg.message);
        else if (msg.result !== undefined) result = msg.result;
      };
      child.stdout.setEncoding('utf8');
      child.stdout.on('data', (d) => {
        buffer += d;
        for (let i = buffer.indexOf('\n'); i >= 0; i = buffer.indexOf('\n')) { line(buffer.slice(0, i).trim()); buffer = buffer.slice(i + 1); }
      });
      child.stderr.on('data', (d) => { errors += d; });
      child.stdin.on('error', () => {});
      child.on('error', (e) => { clearTimeout(timer); reject(fail('powershell_unavailable', e.message)); });
      child.on('close', (code) => {
        clearTimeout(timer);
        if (stopped) resolve({ stopped: true });
        else if (failure) reject(failure);
        else if (code !== 0 || result === undefined) reject(fail('script_failed', errors.slice(0, 400)));
        else resolve({ result });
      });
      arm();
    });
  } finally { await fs.promises.rm(temp, { recursive: true, force: true }); }
}

module.exports = { run };
