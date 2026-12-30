'use strict';
const crypto = require('node:crypto');
const { parse } = require('./intent');
const { norm } = require('./text');
const { digest, newId, TERMINAL } = require('./store');

const INTERRUPTED = Symbol('interrupted');
const err = (code) => Object.assign(new Error(code), { code });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/**
 * The only dispatcher. One task at a time. Approval binds to an exact plan, and the
 * single write goes through commit(), which checks the epoch synchronously first.
 */
class TaskManager {
  constructor({ skills, runs, adapters, settings, onChange = () => {}, interpret = null, desktop = null, live = null }) {
    Object.assign(this, { skills, runs, adapters, settings, onChange, interpret, desktop, live });
    this.task = null;
    this.notice = null;
    this.loop = Promise.resolve();
    this.inputSeq = 0;
  }

  // ---- state -----------------------------------------------------------------
  pending(t = this.task) { return !!t && !TERMINAL.has(t.state) && !t.committing; }
  set(t, patch) {
    Object.assign(t, patch, { updatedAt: new Date().toISOString() });
    this.runs.put(t);
    if (this.task === t) this.onChange();
  }
  log(t, type, data = {}) { t.journal.push({ at: new Date().toISOString(), type, revision: t.revision, ...data }); }
  say(code, params) { this.notice = { code, params, at: Date.now() }; this.onChange(); return { ok: false, code }; }
  view() {
    const t = this.task;
    if (!t) return { notice: this.notice };
    const { baseline, held, ...rest } = t;
    return {
      ...rest, notice: this.notice,
      can: {
        approve: t.state === 'approval', pause: t.state === 'running' && !t.committing && !t.directPlan,
        resume: t.state === 'paused' && (!!t.agent || (!!t.plan && t.approvedToken === t.plan.token)),
        stop: !TERMINAL.has(t.state) && !t.stopRequested
      }
    };
  }

  /** Synchronous local freeze, called on the first keystroke or mic press. No provider involved. */
  freeze(reason) {
    const t = this.task;
    this.desktopPlanning?.abort();
    if (t && t.state === 'running' && !t.committing) {
      if (t.directPlan) { this.stopDirect(t, reason); return true; }
      t.epoch++;
      if (t.agent && this.desktopWork?.id === t.id) this.desktopWork.controller.abort();
      this.log(t, 'paused', { reason });
      this.set(t, { state: 'paused', message: { code: reason !== 'input' ? (t.agent ? 'paused_by_user' : 'paused') : t.agent ? 'paused_live' : 'paused_for_input' } });
      return true;
    }
    return false;
  }

  // ---- input -----------------------------------------------------------------
  async handleText(text, source = 'text') {
    const seq = ++this.inputSeq;
    this.notice = null;
    this.freeze('input');
    // A write already in flight cannot be recalled. Report its real result, then read the new request.
    if (this.task && this.task.committing) { this.say('wait_for_verification'); await this.loop; if (seq !== this.inputSeq) return { ok: false, code: 'superseded' }; this.notice = null; }

    const active = this.pending() ? this.task : null;
    if (active?.agent) return this.agentInput(active, text, source, seq);
    const blocked = this.liveBlocked(); // null when SkyGlide may look at the screen and act by itself
    let intent = parse(text, active && { goal: active.goal, missing: active.missing?.slot });
    const asked = ['unknown', 'new'].includes(intent.kind) && this.asksForMethod(text);
    if (asked) return this.beginWorkflow(asked, text, source, seq);
    if (intent.kind === 'unknown' && !active) intent = this.byAlias(text) || intent;
    // Nothing has to be taught first: without a saved method, a new request is simply carried out live.
    const taught = intent.kind === 'new' && this.usable().some((s) => s.goal === intent.goal && (!intent.app || s.app === intent.app));
    if (!blocked && intent.kind === 'new' && !taught) return this.beginAgent(text, source, seq);
    if (blocked && this.live && (intent.kind === 'unknown' || (intent.kind === 'new' && !taught))) {
      const named = this.namedWorkflow(text);
      if (named) return this.beginWorkflow(named, text, source, seq);
    }
    if (intent.kind === 'unknown' && this.desktop) {
      const planning = this.desktopPlanning = new AbortController();
      let plan;
      try { plan = await this.desktop.plan(text, { signal: planning.signal }); }
      catch (error) {
        if (planning.signal.aborted || seq !== this.inputSeq) return { ok: false, code: 'superseded' };
        if (blocked) return this.say(error.code || 'desktop_failed', { candidates: error.candidates });
      } finally { if (this.desktopPlanning === planning) this.desktopPlanning = null; }
      if (planning.signal.aborted || seq !== this.inputSeq) return { ok: false, code: 'superseded' };
      // Opening an app is the same either way, and quicker without a model. Everything else needs eyes.
      if (plan && (blocked || plan.kind === 'open_app')) return this.beginDirect(plan, text, source, seq);
    }
    if (intent.kind === 'unknown' && !blocked) return this.beginAgent(text, source, seq);
    if (intent.kind === 'unknown' && this.interpret) {
      const guess = await this.interpret(text, active && { goal: active.goal }).catch(() => null);
      if (seq !== this.inputSeq) return { ok: false, code: 'superseded' };
      if (guess) intent = guess;
    }

    switch (intent.kind) {
      case 'stop': return this.stop();
      case 'cancel': return this.cancel();
      case 'pause': this.freeze('user'); return { ok: true };
      case 'resume': return this.resume();
      case 'approve': return this.task?.plan ? this.approve(this.task.plan.token) : this.say('nothing_pending');
      case 'modify': return active ? this.modify(active, intent.slots, text, source) : this.say('nothing_pending');
      case 'new': return this.begin(intent, text, source);
      default: return this.say(this.live ? blocked : 'unknown_request');
    }
  }

  async beginDirect(plan, text, source, seq) {
    const previous = this.task;
    if ((previous?.directPlan || previous?.agent) && previous.state === 'stopping') await this.loop;
    else if (this.pending()) await this.cancel('superseded');
    if (seq !== this.inputSeq) return { ok: false, code: 'superseded' };

    const now = new Date().toISOString();
    const t = {
      id: newId('run'), goal: 'desktop_direct', app: 'desktop', state: 'understanding', revision: 1, epoch: 0,
      directPlan: plan, args: {}, utterances: [{ text, source, at: now }], trace: [], journal: [],
      createdAt: now, committing: false, superseded: []
    };
    this.task = t;
    this.log(t, 'request');
    t.plan = { token: crypto.randomUUID(), revision: 1, args: {}, route: plan.description, target: { title: plan.app } };
    if (plan.requiresApproval) {
      this.set(t, { state: 'approval' });
      return { ok: true, code: 'approval' };
    }
    this.set(t, {});
    this.start(t);
    return { ok: true, code: 'running', runId: t.id };
  }

  async executeDirect(t, controller) {
    let result;
    try {
      if (controller.signal.aborted) return;
      result = await this.desktop.run(t.directPlan, { signal: controller.signal, onStep: (step) => {
        if (controller.signal.aborted) return;
        t.trace.push({ action: 'desktop', name: step.label, status: step.status || 'done', at: new Date().toISOString() });
        this.set(t, {});
      } });
    } catch (error) {
      result = { status: 'blocked', detail: error.message };
    } finally {
      if (this.desktopWork?.controller === controller) this.desktopWork = null;
      const stopped = controller.signal.aborted || result?.status === 'stopped';
      const state = stopped ? 'stopped' : ['verified', 'completed'].includes(result?.status) ? result.status : 'blocked';
      this.log(t, state);
      this.remember(t, result?.say?.en || result?.detail || state);
      this.set(t, { state, verification: { ...result, app: 'desktop', status: state }, message: null });
    }
  }

  stopDirect(t, reason) {
    if (t.state === 'stopping') return;
    this.log(t, 'stop_requested', { reason });
    if (this.desktopWork?.id === t.id) {
      this.set(t, { state: 'stopping', stopRequested: true });
      this.desktopWork.controller.abort();
    } else {
      this.set(t, { state: 'stopped', plan: null });
    }
  }

  byAlias(text) {
    const t = norm(text);
    const s = this.usable().find((k) => k.goal !== 'workflow' && [k.name, ...k.aliases].some((a) => norm(a).length > 2 && t.includes(norm(a))));
    if (!s) return null;
    const p = parse(`${s.goal === 'create_folder' ? 'create folder' : 'highlight cells'} ${text}`);
    return p.kind === 'new' ? { ...p, app: s.app, goal: s.goal } : null;
  }
  usable() { return this.skills.list().filter((s) => !s.archived && this.skills.activeVersion(s)); }

  async begin(intent, text, source) {
    if (this.pending()) await this.cancel('superseded');
    const now = new Date().toISOString();
    const t = {
      id: newId('run'), goal: intent.goal, app: intent.app || null, state: 'understanding', revision: 1, epoch: 0, args: { ...intent.slots },
      utterances: [{ text, source, at: now }], superseded: [], trace: [], journal: [], createdAt: now, committing: false
    };
    this.task = t;
    this.log(t, 'request');
    this.set(t, {});

    let options = this.usable().filter((s) => s.goal === intent.goal && (!intent.app || s.app === intent.app));
    const said = norm(text);
    const named = options.filter((s) => [s.name, ...s.aliases].some((a) => norm(a).length > 2 && said.includes(norm(a))));
    if (named.length) options = named;
    const preferred = options.filter((s) => s.preferred);
    if (options.length > 1 && preferred.length === 1) options = preferred;
    if (!options.length) { this.set(t, { state: 'blocked', message: { code: this.live ? this.liveBlocked() || 'no_skill' : 'no_skill', params: { app: intent.app } } }); return { ok: false, code: 'no_skill' }; }
    if (options.length > 1) return this.ask(t, 'skill', options.map((s) => ({ id: s.id, label: s.name, app: s.app, route: this.skills.activeVersion(s).route })));
    return this.useSkill(t, options[0]);
  }
  useSkill(t, skill) {
    const v = this.skills.activeVersion(skill);
    Object.assign(t, { skillId: skill.id, skillName: skill.name, versionId: v.id, versionN: v.n, app: skill.app });
    return this.plan(t);
  }
  version(t) {
    const v = this.skills.get(t.skillId)?.versions.find((x) => x.id === t.versionId);
    if (!v || !this.skills.isIntact(v)) throw err('version_unavailable');
    return v;
  }
  ask(t, slot, options) {
    this.set(t, { state: 'clarify', missing: { slot, options: options || null }, message: { code: `ask_${slot}` }, plan: null, approvedToken: null });
    return { ok: true, code: 'clarify' };
  }

  async modify(t, slots, text, source = 'choice') {
    if (slots.folder_name && t.args.folder_name && slots.folder_name !== t.args.folder_name) t.superseded.push(t.args.folder_name);
    t.epoch++;
    t.revision++;
    Object.assign(t, { args: { ...t.args, ...slots }, plan: null, approvedToken: null, allowDuplicate: false });
    t.utterances.push({ text, source, at: new Date().toISOString() });
    this.log(t, 'revised', { args: t.args });
    this.set(t, { state: 'understanding' });
    if (!t.skillId) return this.ask(t, 'skill', t.missing?.options);
    return this.plan(t);
  }

  async choose(slot, id) {
    const t = this.task;
    if (!t || t.state !== 'clarify' || t.missing?.slot !== slot) return this.say('stale_choice');
    if (t.agent && slot !== 'skill') return this.handleText(id);
    if (t.agent) { const s = this.workflows().find((k) => k.id === id); return s ? this.bindWorkflow(t, s, {}) : this.say('stale_choice'); }
    if (slot === 'skill') {
      const s = this.usable().find((k) => k.id === id);
      return s ? this.useSkill(t, s) : this.say('stale_choice');
    }
    if (slot === 'duplicate') {
      if (id === 'create_anyway') { t.allowDuplicate = true; t.revision++; return this.plan(t); }
      if (id === 'another_name') return this.ask(t, 'folder_name');
      return this.cancel('kept_existing');
    }
    return this.modify(t, { [slot]: id }, String(id));
  }

  // ---- plan and approval -------------------------------------------------------
  async plan(t) {
    const epoch = ++t.epoch;
    this.set(t, { state: 'understanding', missing: null, message: null });
    try {
      // An interrupted attempt may still be unwinding on the same target.
      await this.loop;
      if (t.epoch !== epoch) return { ok: false, code: 'superseded' };
      const adapter = this.adapters[t.app];
      const version = this.version(t);
      if (t.goal === 'create_folder' && !t.args.folder_name) return this.ask(t, 'folder_name');
      if (adapter.missing) {
        const m = await adapter.missing(t.args);
        if (t.epoch !== epoch) return { ok: false, code: 'superseded' };
        if (m) return this.ask(t, m.slot, m.options?.map((o) => ({ id: o, label: o })));
      }
      const { baseline, target, duplicates } = await adapter.preflight(version, t.args);
      if (t.epoch !== epoch) return { ok: false, code: 'superseded' };
      t.baseline = baseline;
      if (duplicates && !t.allowDuplicate) return this.ask(t, 'duplicate', ['keep_existing', 'another_name', 'create_anyway'].map((id) => ({ id })));
      const bound = { run: t.id, revision: t.revision, version: version.digest, args: t.args, target };
      t.plan = {
        token: `${digest(bound).slice(0, 24)}.${crypto.randomBytes(9).toString('hex')}`, revision: t.revision, args: { ...t.args }, target,
        route: version.route, steps: version.steps.map((s) => ({ id: s.id, action: s.action, name: s.target.name, param: s.param, key: s.key, commit: s.commit }))
      };
      this.log(t, 'plan', { args: t.plan.args });
      this.set(t, { state: 'approval' });
      return { ok: true, code: 'approval' };
    } catch (e) {
      if (t.epoch !== epoch) return { ok: false, code: 'superseded' };
      this.log(t, 'blocked', { code: e.code, detail: e.message });
      this.set(t, { state: 'blocked', message: { code: e.code || 'error', detail: e.message } });
      return { ok: false, code: e.code || 'error' };
    }
  }

  /** Returns as soon as the run starts. Progress and outcome arrive as state changes. */
  approve(token) {
    const t = this.task;
    if (!t || t.state !== 'approval' || !t.plan || token !== t.plan.token || t.plan.revision !== t.revision) {
      if (t) { this.log(t, 'approval_rejected', { reason: 'stale' }); this.runs.put(t); }
      return this.say('stale_approval');
    }
    this.log(t, 'approved', { token });
    t.approvedToken = token;
    this.start(t);
    return { ok: true };
  }
  resume() {
    const t = this.task;
    if (t?.agent && t.state === 'paused') { this.log(t, 'resumed'); this.startAgent(t); return { ok: true }; }
    if (!t || t.state !== 'paused' || !t.plan || t.approvedToken !== t.plan.token) return this.say('nothing_to_resume');
    this.log(t, 'resumed');
    this.start(t);
    return { ok: true };
  }
  start(t) {
    if (t.agent) { this.startAgent(t); return; }
    const epoch = ++t.epoch;
    this.notice = null;
    this.set(t, { state: 'running', message: null, missing: null });
    if (t.directPlan) {
      const controller = new AbortController();
      this.desktopWork = { id: t.id, controller };
      this.loop = this.loop.then(() => this.executeDirect(t, controller));
      return;
    }
    // Never let two loops touch one target: the interrupted loop has to unwind first.
    this.loop = this.loop.then(() => this.execute(t, epoch)).catch((e) => {
      this.set(t, { state: t.commitIntentAt ? 'uncertain' : 'blocked', committing: false, message: { code: e.code || 'error', detail: e.message } });
    });
  }

  // ---- execution ----------------------------------------------------------------
  async execute(t, epoch) {
    const guard = () => { if (t.epoch !== epoch) throw INTERRUPTED; };
    const adapter = this.adapters[t.app];
    const token = t.approvedToken;
    const { target, args } = t.plan || {};
    let version;
    try {
      guard();
      version = this.version(t);
      t.trace = [];
      const fresh = await adapter.preflight(version, args);
      guard();
      if (fresh.duplicates && !t.allowDuplicate) { this.ask(t, 'duplicate', ['keep_existing', 'another_name', 'create_anyway'].map((id) => ({ id }))); return; }
      if (digest(this.identity(fresh.target)) !== digest(this.identity(target))) throw err('target_changed');
      t.baseline = fresh.baseline;
      await adapter.prepare(target);
      guard();

      for (const step of version.steps) {
        if (step.commit) break;
        const entry = this.enter(t, step, args);
        try {
          const r = await adapter.runStep(step, args, guard);
          guard();
          if (r.dispatch) await r.dispatch();
          guard();
          this.leave(t, entry, r);
        } catch (e) {
          if (e === INTERRUPTED || step.required || e.code !== 'target_not_found') throw e;
          this.leave(t, entry, {}, 'skipped');
        }
      }

      const commitStep = version.steps.find((s) => s.commit) || { id: 'write', action: 'write', target: { name: 'Save copy' }, commit: true };
      const entry = this.enter(t, commitStep, args);
      const hold = Date.now() + (this.settings().holdMs || 0);
      while (Date.now() < hold) { guard(); await sleep(40); }
      await adapter.precommit({ version, args, target, baseline: t.baseline });
      guard();
      const ready = adapter.write ? { dispatch: () => adapter.write({ args, target }) } : await adapter.runStep(commitStep, args, guard);

      // No await between this check and the dispatch.
      guard();
      if (t.approvedToken !== token || !t.plan || t.plan.token !== token) throw INTERRUPTED;
      this.log(t, 'commit_intent');
      this.set(t, { committing: true, commitIntentAt: new Date().toISOString() });
      try { await ready.dispatch(); this.leave(t, entry, ready); } catch (e) {
        this.log(t, 'dispatch_error', { code: e.code, detail: e.message });
        this.leave(t, entry, ready, 'uncertain');
      }
    } catch (e) {
      for (const s of t.trace) if (s.status === 'active') s.status = 'not_run';
      if (e === INTERRUPTED || t.epoch !== epoch) { this.set(t, {}); return; }
      this.log(t, 'blocked', { code: e.code, detail: e.message });
      this.set(t, { state: 'blocked', message: { code: e.code || 'error', detail: e.message }, retrySafe: true });
      return;
    }
    await this.check(t, adapter, args, target);
  }

  /** Read-only outcome check. It never repeats the write. */
  async check(t, adapter, args, target) {
    this.set(t, { state: 'verifying' });
    let v;
    try { v = await adapter.verify({ baseline: t.baseline, args, target, superseded: t.superseded }); } catch (e) { v = { status: 'uncertain', error: e.message, app: t.app }; }
    this.log(t, 'verified', { status: v.status });
    const state = v.status === 'verified' ? 'verified' : v.status === 'uncertain' ? 'uncertain' : 'mismatch';
    const message = t.stopRequested ? { code: 'stop_after_commit' } : v.status === 'no_effect' ? { code: 'no_effect' } : null;
    if (state === 'verified') this.skills.markVerified(t.skillId, t.versionId, t.id);
    this.set(t, { state: t.stopRequested ? 'stopped' : state, verification: v, message, committing: false, retrySafe: v.status === 'no_effect' });
  }

  identity(target) { const { output, ...rest } = target; return rest; }
  enter(t, step, args) {
    const e = { step: step.id, action: step.action, name: step.target.name, value: step.param ? args[step.param] : undefined, commit: !!step.commit, status: 'active', at: new Date().toISOString() };
    t.trace.push(e);
    this.set(t, {});
    return e;
  }
  leave(t, e, r, status = 'done') {
    Object.assign(e, { status, matchedBy: r.matchedBy, x: r.x, y: r.y });
    this.set(t, {});
  }

  // ---- interruption ---------------------------------------------------------------
  pause() { return this.freeze('user') ? { ok: true } : this.say('nothing_to_pause'); }

  async stop() {
    this.desktopPlanning?.abort();
    const t = this.task;
    if (!t || TERMINAL.has(t.state)) return this.say('nothing_pending');
    if (t.directPlan || t.agent) { this.stopDirect(t, 'user'); return { ok: true, code: 'stopping' }; }
    if (t.committing) { t.stopRequested = true; this.log(t, 'stop_requested_after_commit'); this.set(t, {}); return { ok: true, code: 'stop_after_commit' }; }
    const touched = t.trace.length > 0;
    t.epoch++;
    this.log(t, 'stopped');
    this.set(t, { state: 'stopped', message: { code: 'stopped_before_commit' }, plan: null, approvedToken: null });
    if (touched) {
      // Confirm on the target that nothing was written.
      await this.loop;
      const e = await this.effectNow(t).catch(() => null);
      if (e) this.set(t, { stopCheck: e });
    }
    return { ok: true };
  }
  async effectNow(t) {
    const adapter = this.adapters[t.app];
    if (!adapter.observe || !adapter.isOpen() || !t.baseline) return null;
    const known = new Set(t.baseline.folders.map((f) => f.id));
    const obs = await adapter.observe();
    return { source: obs.source, newFolders: obs.folders.filter((f) => !known.has(f.id)).length };
  }
  async cancel(code = 'cancelled') {
    const t = this.task;
    if (!this.pending(t)) return this.say('nothing_pending');
    if (t.directPlan || t.agent) { this.stopDirect(t, code); return { ok: true }; }
    t.epoch++;
    this.log(t, 'cancelled', { code });
    this.set(t, { state: 'cancelled', message: { code }, plan: null, approvedToken: null });
    return { ok: true };
  }

  /** Re-inspect a run whose write may or may not have happened. */
  async reconcile(runId) {
    const t = this.runs.get(runId);
    if (!t || t.state !== 'uncertain' || !t.plan || !t.baseline) return this.say('cannot_reconcile');
    if (this.pending() || this.task?.committing) return this.say('busy');
    this.task = t;
    const adapter = this.adapters[t.app];
    if (!adapter.isOpen()) await adapter.open();
    this.log(t, 'reconcile');
    this.loop = this.check(t, adapter, t.plan.args, t.plan.target);
    await this.loop;
    return { ok: true, code: t.state };
  }
  clear() { if (!this.pending() && !this.task?.committing) { this.task = null; this.notice = null; this.onChange(); } return { ok: true }; }
}

Object.assign(TaskManager.prototype, require('./agent-tasks'));

module.exports = { TaskManager };
