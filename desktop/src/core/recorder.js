'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { newId, writeJson, readJson } = require('./store');
const { learnFolderMethod } = require('./learner');
const { sleep } = require('../adapters/surface');
const { learnExcelMethod, readRules } = require('../adapters/excel');
const { learnWorkflow, enrich } = require('../agent/workflow');

const same = (a, b) => ['role', 'name', 'id'].every((k) => a[k] === b[k]) && a.hosts.join() === b.hosts.join();

/** Records one demonstration in one chosen target. Capture ends before analysis starts. */
class Recorder {
  /** @param {{dir, onChange?, host?, understand?:(candidate, frames:string[])=>Promise<string|null>}} o */
  constructor({ dir, onChange = () => {}, host = null, understand = null }) { this.host = host; this.understand = understand; this.dir = path.join(dir, 'recordings'); this.onChange = onChange; this.current = null; }

  async start(adapter, { workbook } = {}) {
    if (this.current) throw Object.assign(new Error('already recording'), { code: 'already_recording' });
    const id = newId('rec');
    const rec = { id, app: adapter.app, adapter, dir: path.join(this.dir, id), events: [], frames: [], active: true, starting: true, startedAt: Date.now() };
    this.current = rec;
    this.onChange();
    try {
      fs.mkdirSync(rec.dir, { recursive: true });
      if (adapter.app === 'desktop') {
        rec.onEvent = (e) => {
          if (!rec.active) return;
          rec.events.push(e);
          if (e.frame) { e.frameIndex = rec.frames.length; rec.frames.push({ file: e.frame, t: e.t }); }
          this.onChange();
        };
        this.host.on('event', rec.onEvent);
        await this.host.call('record', { dir: rec.dir, frames: 1 });
        rec.loop = Promise.resolve();
      } else if (adapter.app === 'excel') {
        const source = adapter.resolveWorkbook(workbook);
        rec.file = path.join(rec.dir, path.basename(source)); // demonstrate on a copy
        fs.copyFileSync(source, rec.file);
        rec.before = await readRules(rec.file);
        rec.loop = Promise.resolve();
      } else {
        await adapter.open();
        const obs = await adapter.observe();
        await adapter.gotoScope(obs.parents[0].id);
        rec.before = await adapter.observe();
        rec.after = rec.before;
        await adapter.surface().sg('record', true);
        rec.loop = this.poll(rec);
      }
      rec.startedAt = Date.now();
      rec.starting = false;
    } catch (e) { this.release(rec); rec.active = false; this.current = null; fs.rmSync(rec.dir, { recursive: true, force: true }); this.onChange(); throw e; }
    this.onChange();
    return this.view();
  }

  release(rec) { if (rec.onEvent) this.host.off('event', rec.onEvent); }
  /** Nothing is observed while paused. Only desktop demonstrations can be paused. */
  async pause(on) {
    const rec = this.current;
    if (!rec || rec.app !== 'desktop') return;
    await this.host.call('record-pause', { on: on ? 1 : 0 });
    rec.paused = !!on;
    this.onChange();
  }

  async drain(rec) {
    const s = rec.adapter.surface();
    if (!(await s.sg('recording'))) await s.sg('record', true);
    for (const e of await s.sg('drain')) {
      const last = rec.events[rec.events.length - 1];
      if (e.action === 'fill' && last && last.action === 'fill' && same(last.target, e.target)) { last.value = e.value; last.t = e.t; } else rec.events.push(e);
    }
    const obs = await rec.adapter.observe();
    if (!rec.effectAt && obs.folders.length !== rec.before.folders.length) rec.effectAt = Date.now();
    rec.after = obs;
  }
  async frame(rec) {
    const bytes = await rec.adapter.surface().screenshot();
    const f = { file: `${String(rec.frames.length + 1).padStart(4, '0')}.jpg`, t: Date.now() };
    fs.writeFileSync(path.join(rec.dir, f.file), bytes);
    rec.frames.push(f);
  }
  async poll(rec) {
    let nextFrame = 0;
    while (rec.active) {
      if (!rec.adapter.isOpen()) { rec.closed = true; break; }
      try {
        await this.drain(rec);
        if (Date.now() >= nextFrame && rec.frames.length < 600) { nextFrame = Date.now() + 500; await this.frame(rec); }
      } catch (e) { rec.lastError = e.message; }
      this.onChange();
      await sleep(150);
    }
  }

  async stop() {
    const rec = this.current;
    if (!rec || rec.starting) throw Object.assign(new Error('not recording'), { code: 'not_recording' });
    if (rec.app === 'desktop') {
      rec.starting = true; // the last events are still being written
      this.onChange();
      await this.host.call('record-stop', {}, { timeout: 15000 }).catch((e) => { rec.lastError = e.message; });
      this.release(rec);
    }
    rec.active = false;
    await rec.loop;
    let candidate;
    if (rec.app === 'desktop') {
      candidate = learnWorkflow(rec);
      const at = new Map(rec.frames.map((f, i) => [f.file, i]));
      for (const s of candidate.steps) s.evidence = { t: s.evidence.t, frame: at.get(s.evidence.file) ?? 0 };
      if (this.understand && candidate.steps.length) {
        const wanted = [...new Set(candidate.steps.map((s) => s.evidence.frame))].filter((i) => rec.frames[i]);
        const few = wanted.filter((_, i) => i % Math.ceil(wanted.length / 8) === 0);
        try {
          const read = await this.understand(candidate, few.map((i) => fs.readFileSync(path.join(rec.dir, rec.frames[i].file)).toString('base64')));
          if (read) candidate = enrich(candidate, read);
        } catch (e) { candidate.notes.push('not_understood'); }
      }
    } else if (rec.app === 'excel') {
      rec.after = await readRules(rec.file);
      candidate = learnExcelMethod(rec);
    } else {
      if (rec.adapter.isOpen()) {
        await this.drain(rec).catch(() => {});
        await this.frame(rec).catch(() => {});
        await rec.adapter.surface().sg('record', false).catch(() => {});
      }
      candidate = learnFolderMethod(rec);
      if (rec.closed) candidate.issues.push('target_closed');
      for (const s of candidate.steps) {
        const i = rec.frames.findIndex((f) => f.t >= s.evidence.t);
        s.evidence.frame = i < 0 ? rec.frames.length - 1 : i;
      }
    }
    candidate.recordingId = rec.id;
    this.current = null;
    const meta = {
      id: rec.id, app: rec.app, startedAt: rec.startedAt, durationMs: Date.now() - rec.startedAt,
      events: rec.events, frames: rec.frames, before: rec.before, after: rec.after, candidate
    };
    writeJson(path.join(rec.dir, 'meta.json'), meta);
    this.onChange();
    return meta;
  }
  async cancel() {
    const rec = this.current;
    if (!rec) return;
    if (rec.app === 'desktop') { await this.host.call('record-stop').catch(() => {}); this.release(rec); }
    rec.active = false; await rec.loop; this.current = null;
    fs.rmSync(rec.dir, { recursive: true, force: true });
    this.onChange();
  }

  view() {
    const r = this.current;
    return r && { id: r.id, app: r.app, starting: r.starting, startedAt: r.startedAt, events: r.events.length, frames: r.frames.length, effect: !!r.effectAt, paused: !!r.paused, lastApp: r.app === 'desktop' ? r.events.at(-1)?.win?.app || null : null, file: r.file || null, closed: !!r.closed };
  }
  safe(id) { if (!/^rec_\w+$/.test(id)) throw new Error('bad recording id'); return path.join(this.dir, id); }
  meta(id) { return readJson(path.join(this.safe(id), 'meta.json'), null); }
  frameUrl(id, i) {
    const m = this.meta(id);
    if (!m || !m.frames[i]) return null;
    return `data:image/jpeg;base64,${fs.readFileSync(path.join(this.safe(id), m.frames[i].file)).toString('base64')}`;
  }
  remove(id) { fs.rmSync(this.safe(id), { recursive: true, force: true }); }
  list() {
    if (!fs.existsSync(this.dir)) return [];
    return fs.readdirSync(this.dir).filter((d) => /^rec_\w+$/.test(d)).map((d) => this.meta(d)).filter(Boolean)
      .map(({ id, app, startedAt, durationMs, frames }) => ({ id, app, startedAt, durationMs, frames: frames.length }));
  }
}

module.exports = { Recorder };
