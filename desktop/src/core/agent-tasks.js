'use strict';
// How live computer use and taught workflows run as tasks: one at a time, interruptible at
// any moment, and continued in the same conversation when the user corrects or answers.
const crypto = require('node:crypto');
const { parse } = require('./intent');
const { norm } = require('./text');
const { newId } = require('./store');
const { createSession, addMessage } = require('../agent/agent');
const { replay } = require('../agent/replay');
const { matchSkill, bindLocal } = require('../agent/workflow');
const { isCell, withoutPlace } = require('../agent/sheet');

// A spoken yes or no is often several words: "نعم نفذي", "إيه تمام سويها", "yes go ahead". Every word has to belong to it.
const YES = new Set('نعم ايه ايوه ايوا اي يب اوكي اوك تمام طيب اكيد يلا موافق موافقه وافق نفذ نفذي نفذها نفذيها سو سوي سوها سويها ابدا ابدئي كمل كملي yes yep yeah ok okay sure do it go ahead approve approved run'.split(' '));
const NO = new Set('لا لاء مو مب موافق موافقه تنفذ تنفذي تنفذها تنفذيها تسوي تسويها تسوينها خلاص الغ الغي الغيها no nope dont do not it run cancel'.split(' '));
const POLITE = new Set('لو سمحت سمحتي من فضلك الله يعافيك الحين الان please now'.split(' '));
const spoken = (text) => norm(text).replace(/['’]/g, '').split(/[^\p{L}\p{N}]+/u).filter((w) => w && !POLITE.has(w));
const agrees = (text) => { const w = spoken(text); return w.length > 0 && w.length <= 6 && w.every((x) => YES.has(x)); };
const refuses = (text) => { const w = spoken(text); return w.length > 0 && w.length <= 5 && /^(?:لا|لاء|no|nope|dont|do|مو|مب|خلاص|الغ|الغي|الغيها|cancel)$/.test(w[0]) && (w[0] !== 'do' || w[1] === 'not') && w.every((x) => NO.has(x)); };
const answers = (text) => /^(?:نعم|ايه|ايوه|ايوا|اي|يب|اوكي|تمام|طيب|اكيد|موافق|موافقه|لا|لاء|yes|yep|yeah|ok|okay|sure|no|nope)$/.test(spoken(text)[0] || '');
const MEMORY_MS = 30 * 60000;
const token = () => crypto.randomUUID();

/** Methods added to TaskManager. `this.live` is {engine, ready(), bind(params, text)}. */
module.exports = {
  /** Null when the model may look and act; otherwise the reason it may not. */
  liveBlocked() { return this.live ? this.live.ready() : 'agent_unavailable'; },
  workflows() { return this.usable().filter((s) => s.goal === 'workflow'); },
  lang() { return this.settings().lang === 'en' ? 'en' : 'ar'; },
  recall() { return (this.memory || []).filter((m) => Date.now() - m.at < MEMORY_MS).slice(-6); },
  remember(t, outcome) {
    this.memory = [...this.recall(), { at: Date.now(), said: t.utterances.map((u) => u.text).join(' / ').slice(0, 600), outcome: String(outcome).slice(0, 600) }];
  },

  async takeOver(seq) {
    if (this.task && ['directPlan', 'agent'].some((k) => this.task[k]) && this.task.state === 'stopping') await this.loop;
    else if (this.pending()) await this.cancel('superseded');
    return seq === this.inputSeq;
  },
  newAgentTask(text, source) {
    const now = new Date().toISOString();
    const t = { id: newId('run'), goal: 'agent', app: 'desktop', agent: true, state: 'understanding', revision: 1, epoch: 0, args: {}, utterances: [{ text, source, at: now }], trace: [], journal: [], createdAt: now, committing: false, superseded: [] };
    this.task = t;
    this.log(t, 'request');
    return t;
  },
  async beginAgent(text, source, seq) {
    if (!(await this.takeOver(seq))) return { ok: false, code: 'superseded' };
    const t = this.newAgentTask(text, source);
    const skills = this.workflows().map((s) => { const v = this.skills.activeVersion(s); return { id: s.id, name: s.name, aliases: s.aliases, objective: v.objective, params: v.params }; });
    this.session = createSession({ text, lang: this.lang(), memory: this.recall(), skills });
    this.set(t, {});
    this.startAgent(t);
    return { ok: true, code: 'running', runId: t.id };
  },

  // ---- taught workflows ------------------------------------------------------------
  namedWorkflow(text) { return matchSkill(text, this.workflows()); },
  /** The request names a saved method outright, so that method is used and nothing else is tried first. */
  asksForMethod(text) { const hit = this.live && !this.byAlias(text) ? this.namedWorkflow(text) : null; return hit?.sure ? hit : null; },
  async beginWorkflow(hit, text, source, seq) {
    if (!(await this.takeOver(seq))) return { ok: false, code: 'superseded' };
    const t = this.newAgentTask(text, source);
    this.session = null;
    if (hit.several) return this.ask(t, 'skill', hit.several.map((s) => ({ id: s.id, label: s.name, app: s.app, route: this.skills.activeVersion(s).route })));
    return this.bindWorkflow(t, hit.skill, {});
  },
  async bindWorkflow(t, skill, values) {
    const v = this.skills.activeVersion(skill), epoch = ++t.epoch;
    Object.assign(t, { skillId: skill.id, skillName: skill.name, versionId: v.id, versionN: v.n, params: v.params });
    this.set(t, { state: 'understanding', message: null, missing: null });
    const said = t.utterances.at(-1).text, names = new Set(v.params.map((p) => p.name));
    const text = v.steps.some(isCell) ? withoutPlace(said) : said;
    let found = { ...bindLocal(v.params, text), ...values };
    if (v.params.some((p) => !(p.name in found)) && !this.liveBlocked() && !Object.keys(values).length) found = { ...found, ...(await this.live.bind(v.params, text).catch(() => ({}))) };
    if (t.epoch !== epoch) return { ok: false, code: 'superseded' };
    t.args = Object.fromEntries(Object.entries(found).filter(([k, x]) => names.has(k) && String(x).trim()));
    return this.planWorkflow(t);
  },
  planWorkflow(t) {
    const version = this.version(t), open = version.params.find((p) => !(p.name in t.args));
    if (open) {
      const label = open.label || version.steps.find((s) => s.param === open.name && isCell(s))?.target.name || open.name, ar = this.lang() === 'ar';
      this.set(t, { state: 'clarify', plan: null, approvedToken: null, missing: { slot: open.name, options: null },
        message: { code: 'ask_value', text: ar ? `ما قيمة «${label}» هذه المرة؟ (في الشرح كانت: ${open.example})` : `What should “${label}” be this time? (It was “${open.example}” when you taught me.)` } });
      return { ok: true, code: 'clarify' };
    }
    t.plan = { token: token(), revision: t.revision, args: { ...t.args }, params: version.params, target: {}, route: version.route, workflow: true };
    this.set(t, { state: 'approval', message: null, missing: null });
    return { ok: true, code: 'approval' };
  },

  // ---- running ----------------------------------------------------------------------
  startAgent(t) {
    const epoch = ++t.epoch, controller = new AbortController();
    const approved = !!t.plan && t.approvedToken === t.plan.token;
    if (t.plan?.workflow && approved) {
      t.started = true;
      this.progress = { next: 0, checks: [], how: {} };
      const v = this.version(t);
      // Steps on cells are exact, so they are carried out exactly as taught. The model helps only where a control moved.
      t.withModel = !this.liveBlocked() && !v.steps.some(isCell);
      this.session ||= createSession({ text: t.utterances.at(-1).text, lang: this.lang(), memory: this.recall() });
      this.session.method = { name: t.skillName, objective: v.objective, steps: v.steps, values: { ...t.args }, covered: {} };
    } else if (approved && t.held && !t.held.replay) this.session.approved = t.held;
    const from = approved && t.held?.replay ? t.held.replay : null;
    t.held = null;
    this.notice = null;
    this.set(t, { state: 'running', message: null, missing: null, plan: null, approvedToken: null, say: null });
    this.desktopWork = { id: t.id, controller };
    this.loop = this.loop.then(() => this.executeAgent(t, epoch, controller, from));
  },
  async executeAgent(t, epoch, controller, from) {
    const { signal } = controller;
    const onStep = ({ label, status, step }) => {
      const entry = { action: 'desktop', name: label, status, step, at: new Date().toISOString() };
      t.trace.push(entry);
      this.set(t, {});
      return (next) => { entry.status = next; if (next === 'waiting') t.trace.splice(t.trace.indexOf(entry), 1); this.set(t, {}); };
    };
    let r;
    try {
      if (signal.aborted) r = { status: 'stopped' };
      else if (t.skillId && !t.withModel) r = await replay({ agent: this.live.engine, version: this.version(t), args: t.args, signal, onStep, lang: this.lang(), state: this.progress, request: t.utterances.map((u) => u.text).join(' . '), ...(from || { from: this.progress.next }) });
      else r = await this.live.engine.run(this.session, { signal, onStep, onSay: (say) => this.set(t, { say }) });
      if (r.status === 'failed' && ['target_not_found', 'target_ambiguous'].includes(r.code) && t.skillId && !t.withModel && !this.liveBlocked()) {
        this.carryOver(t);
        r = await this.live.engine.run(this.session, { signal, onStep, onSay: (say) => this.set(t, { say }) });
      }
    } catch (e) { r = { status: 'failed', code: e.code || 'error', detail: e.message }; }
    if (this.desktopWork?.controller === controller) this.desktopWork = null;
    if (t.stopRequested) {
      this.log(t, 'stopped');
      this.remember(t, 'stopped by the user');
      this.set(t, { state: 'stopped', message: null, verification: { app: 'desktop', status: 'stopped', detail: this.lang() === 'ar' ? 'توقفت. ما اكتمل قبل الإيقاف بقي كما هو.' : 'Stopped. Anything already done was left as it is.' } });
      return;
    }
    if (signal.aborted || t.epoch !== epoch) return; // paused or replaced; that state is already set
    this.settleAgent(t, r);
  },
  /** Hands a method that is part way through to the model, with what is already done marked as done. */
  carryOver(t) {
    const { method } = this.session || {};
    if (method && !t.withModel) {
      method.covered = { ...method.covered, ...this.progress?.how };
      const cells = Object.values(this.progress?.written || {}).map((w) => `${w.now.cell} = ${w.now.formula} (sheet ${w.at.sheet} of ${w.at.book})`);
      if (cells.length) this.session.log.push(`did: entered and read back ${cells.join('; ')}. Do not enter these again unless the user corrects them.`);
    }
    t.withModel = true;
  },
  settleAgent(t, r) {
    const ar = this.lang() === 'ar', both = (s) => ({ ar: s, en: s });
    this.log(t, r.status, { code: r.code });
    if (r.status === 'ask') {
      this.set(t, { state: 'clarify', message: { code: 'agent_question', text: r.message }, missing: { slot: 'agent', options: r.options.length ? r.options.map((o) => ({ id: o, label: o })) : null } });
    } else if (r.status === 'confirm') {
      t.held = r.pending || { replay: { from: r.from, approved: true } };
      t.plan = { token: token(), revision: t.revision, args: {}, route: r.label, reason: r.reason || null, target: { title: r.target } };
      this.set(t, { state: 'approval' });
    } else if (r.status === 'skill') {
      const skill = this.workflows().find((s) => s.id === r.skill);
      // Keep the conversation, so a correction to the values is still understood.
      this.bindWorkflow(t, skill, r.values).catch((e) => this.set(t, { state: 'blocked', message: { code: e.code || 'error' } }));
    } else if (r.status === 'done') {
      const wrong = r.wrong?.length, sure = r.check ? r.check.achieved === true : !!r.checks?.length;
      const message = r.message || (wrong ? (ar ? 'نُفّذت الخطوات، لكن قيمة مكتوبة لا تطابق المطلوب.' : 'The steps ran, but a typed value does not match.')
        : sure ? (ar ? 'نُفّذت طريقتك، وطابقت القيم المكتوبة.' : 'Your method was carried out and the typed values were read back.')
          : (ar ? 'نُفّذت كل خطوات طريقتك. راجع النتيجة.' : 'Every step of your method was carried out. Check the result.'));
      const state = wrong ? 'mismatch' : sure ? 'verified' : 'completed';
      if (state === 'verified' && t.skillId) this.skills.markVerified(t.skillId, t.versionId, t.id);
      this.remember(t, message);
      this.set(t, { state, message: null, say: null, verification: { app: 'desktop', status: state, detail: message, evidence: r.check?.evidence || null, method: r.method || null, checks: r.checks || null, say: both(message) } });
    } else {
      const code = r.code || 'error';
      this.remember(t, `failed: ${r.message || r.detail || code}`);
      this.set(t, { state: 'blocked', say: null, message: { code, detail: r.message ? undefined : r.detail }, verification: { app: 'desktop', status: 'blocked', code, detail: r.message || r.detail || code, evidence: r.check?.evidence || null, ...(r.message && { say: both(r.message) }) } });
    }
  },

  /** Anything the user says while such a task is open: an answer, a correction, a yes or a stop. */
  async agentInput(t, text, source, seq) {
    const { kind } = parse(text);
    if (kind === 'stop') return this.stop();
    if (kind === 'cancel') return this.cancel();
    if (kind === 'pause') return { ok: true };
    if (t.state === 'approval' && (kind === 'approve' || agrees(text))) return this.approve(t.plan.token);
    if (t.state === 'approval' && t.plan.workflow && refuses(text)) return this.cancel();
    if (kind === 'resume' && t.state === 'paused') return this.resume();
    await this.loop;
    if (seq !== this.inputSeq || this.task !== t) return { ok: false, code: 'superseded' };
    t.utterances.push({ text, source, at: new Date().toISOString() });
    t.revision++;
    this.log(t, 'message');

    if (t.skillId && !t.started) {
      // The method has not begun, so this is about its values.
      const values = t.state === 'clarify' && t.missing ? { [t.missing.slot]: text.trim() } : bindLocal(t.params, this.version(t).steps.some(isCell) ? withoutPlace(text) : text);
      if (!Object.keys(values).length && !this.liveBlocked()) Object.assign(values, await this.live.bind(t.params, text).catch(() => ({})));
      if (seq !== this.inputSeq) return { ok: false, code: 'superseded' };
      const fix = parse(`لا، ${text.replace(/^\s*(?:لا|no)[\s،,]*/i, '')}`, { goal: 'create_folder' }).slots?.folder_name;
      if (!Object.keys(values).length && t.params.length === 1 && fix) values[t.params[0].name] = fix;
      if (Object.keys(values).length) { t.args = { ...t.args, ...values }; return this.planWorkflow(t); }
      // An unclear answer is asked again. It is never carried out as a request of its own.
      if (t.state === 'approval' && answers(text)) return this.planWorkflow(t);
    }
    if (this.liveBlocked()) {
      // Without a model a running method cannot be bent; the new words are a request of their own.
      await this.cancel('superseded');
      return this.handleText(text, source);
    }
    if (t.skillId && !t.started) { Object.assign(t, { skillId: null, skillName: null, plan: null }); }
    if (t.state === 'approval' && t.held) this.session.log.push(`note: the user did not approve "${t.plan.route}". Do not do it unless their new message asks for it.`);
    t.held = null; t.plan = null;
    if (this.session) addMessage(this.session, text);
    else this.session = createSession({ text, lang: this.lang(), memory: this.recall() });
    this.carryOver(t);
    this.startAgent(t);
    return { ok: true, code: 'running', runId: t.id };
  },
  /** The sound that paused the work was not a request, so carry on. */
  resumeAfterNoise() { if (this.task?.agent && this.task.state === 'paused' && this.task.message?.code === 'paused_live') this.resume(); }
};
