'use strict';
const fs = require('node:fs');
const os = require('node:os');
const net = require('node:net');
const path = require('node:path');
const assert = require('node:assert/strict');
const { _electron } = require('playwright-core');

const ROOT = path.join(__dirname, '..', '..');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(what, fn, ms = 30000) {
  const end = Date.now() + ms;
  let last;
  while (Date.now() < end) {
    try { const v = await fn(); if (v) return v; } catch (e) { if (e.fatal) throw e; last = e; }
    await sleep(100);
  }
  throw new Error(`timed out waiting for: ${what}${last ? ` (${last.message})` : ''}`);
}
const freePort = () => new Promise((ok, no) => {
  const s = net.createServer().once('error', no).listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)); });
});

class Session {
  constructor(name, env = {}) {
    this.name = name;
    this.env = env;
    this.switches = []; // Chromium switches that must exist before Electron starts
    this.quiet = false; // keep only explicit evidence: no process output or state dump
    this.dataDir = fs.mkdtempSync(path.join(os.tmpdir(), `skyglide-e2e-${name}-`));
    this.out = path.join(ROOT, 'artifacts', 'e2e', name);
    fs.rmSync(this.out, { recursive: true, force: true });
    fs.mkdirSync(this.out, { recursive: true });
    this.report = { scenario: name, os: `${os.version()} ${os.release()}`, startedAt: new Date().toISOString(), dataDir: this.dataDir, checks: [] };
    this.shots = 0;
  }
  get data() { return path.join(this.dataDir, 'skyglide-data'); }

  async launch({ workspace = true } = {}) {
    const env = { ...process.env, ...this.env, SKYGLIDE_DATA_DIR: this.dataDir };
    delete env.ELECTRON_RUN_AS_NODE;
    // SKYGLIDE_E2E_EXE runs the same scenario against a built SkyGlide.exe instead of the sources.
    const exe = process.env.SKYGLIDE_E2E_EXE;
    this.report.executable = exe || 'source checkout';
    this.app = await _electron.launch({ executablePath: exe || require('electron'), args: exe ? this.switches : [...this.switches, ROOT], cwd: exe ? path.dirname(exe) : ROOT, env });
    if (!this.quiet) this.app.process().stderr.on('data', (d) => fs.appendFileSync(path.join(this.out, 'electron-stderr.txt'), d));
    this.overlay = await this.window('overlay.html');
    await this.overlay.getByTestId('command').waitFor();
    // After the introduction only the island opens. The scenarios ask for the workspace the way a person does.
    const settings = await until('the settings', () => this.overlay.evaluate(async () => (await window.sky.invoke('state:get')).settings));
    if (settings.onboarded && !workspace) return;
    if (settings.onboarded) await this.overlay.getByTestId('overlay-workspace').click();
    this.workspace = await this.window('app.html');
    this.report.electron = await this.app.evaluate(() => process.versions.electron);
  }
  window(file) { return until(`window ${file}`, () => this.app.windows().find((w) => w.url().includes(file))); }
  async close() { if (this.app) { const a = this.app; this.app = null; await a.close(); } }
  async restart(o) { await this.close(); await this.launch(o); }

  invoke(channel, arg) { return this.workspace.evaluate(([c, a]) => window.sky.invoke(c, a), [channel, arg]); }
  state() { return this.invoke('state:get'); }
  async task(state, ms) {
    const wanted = [].concat(state);
    return until(`task state ${wanted.join('/')}`, async () => {
      const t = (await this.state()).task;
      if (t && ['blocked', 'mismatch', 'uncertain'].includes(t.state) && !wanted.includes(t.state)) this.unexpected = t;
      return t && wanted.includes(t.state) && t;
    }, ms).catch((e) => { if (this.unexpected) e.message += ` | saw ${JSON.stringify({ state: this.unexpected.state, message: this.unexpected.message, verification: this.unexpected.verification })}`; throw e; });
  }
  /** Type into the floating assistant the way a user does. */
  async say(text) {
    const box = this.overlay.getByTestId('command');
    await box.fill(text);
    await box.press('Enter');
  }
  atCommit() { return until('commit hold', async () => { const t = (await this.state()).task; return t.state === 'running' && t.trace.some((s) => s.commit && s.status === 'active') && t; }); }
  hold(ms) { return this.invoke('settings:set', { holdMs: ms }); }

  async teach(app, perform, { name, saveAs, before } = {}) {
    await this.workspace.getByTestId('nav-teach').click();
    await this.workspace.getByTestId(`source-${app}`).click();
    if (before) await before();
    await this.workspace.getByTestId('teach-start').click();
    await until('recording to start', async () => { const r = (await this.state()).recording; return r && !r.starting; }, 60000);
    await perform((await this.state()).recording);
    await this.workspace.getByTestId('teach-stop').click();
    await this.workspace.getByTestId('skill-save').waitFor();
    assert.equal(await this.workspace.getByTestId('issue').count(), 0, 'review shows unresolved issues');
    await this.shot('review');
    await this.workspace.getByTestId('skill-name').fill(name);
    if (saveAs) await this.workspace.getByTestId('save-as').selectOption(saveAs);
    await this.workspace.getByTestId('skill-save').click();
    await this.workspace.getByTestId('page-skill').waitFor();
    const s = (await this.state()).skills.find((k) => k.name === name);
    return { skill: s, version: s.versions.find((v) => v.id === s.activeVersion) };
  }

  check(name, evidence) { this.report.checks.push({ name, at: new Date().toISOString(), evidence }); console.log(`  ok  ${name}`); }
  async shot(label) {
    const n = String(++this.shots).padStart(2, '0');
    // A picture taken while the assistant is resizing freezes its page at the old size and puts buttons out of reach.
    let last = null, same = 0;
    for (let i = 0; i < 40 && same < 4; i++) {
      const size = await this.overlay.evaluate(() => `${innerHeight} ${document.getElementById('stack').offsetHeight + 28}`).catch(() => null);
      same = size && size === last && Math.abs(size.split(' ')[0] - size.split(' ')[1]) < 3 ? same + 1 : 0;
      last = size;
      await sleep(50);
    }
    for (const [k, w] of [['overlay', this.overlay], ['workspace', this.workspace]]) {
      await w.screenshot({ path: path.join(this.out, `${n}-${label}-${k}.png`), timeout: 8000 }).catch((e) => console.warn(`  screenshot ${label}-${k} failed: ${e.message.split('\n')[0]}`));
    }
  }
  async finish(error) {
    if (error) { this.report.error = error.stack; if (this.app) { if (!this.quiet) this.report.finalState = await this.state().catch(() => null); await this.shot('failure').catch(() => {}); } }
    await this.close().catch((e) => { this.report.closeError = e.message; });
    this.report.result = error ? 'fail' : 'pass';
    this.report.finishedAt = new Date().toISOString();
    fs.writeFileSync(path.join(this.out, 'report.json'), JSON.stringify(this.report, null, 2));
  }
}

module.exports = { Session, until, sleep, freePort, ROOT };
