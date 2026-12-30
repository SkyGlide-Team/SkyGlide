'use strict';
// Live computer use: look at the real screen, decide, act, look again. No skill, script or
// command list is involved; the model chooses from the typed actions in ./actions.js.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { parseDecision } = require('./actions');
const { judge: rule } = require('./policy');
const prompt = require('./prompt');
const { findFiles } = require('../direct/search');

const fail = (code, detail) => Object.assign(new Error(detail || code), { code });
const STOPPED = Symbol('stopped');
const LIMITS = { turns: 45, ms: 10 * 60000, invalid: 3, stuck: 3, rejections: 2 };
const OPENABLE = /\.(?:docx?|xlsx?|xlsm|csv|pptx?|pdf|txt|rtf|md|png|jpe?g|gif|bmp|webp|svg|mp3|wav|m4a|mp4|mkv|mov|avi|odt|ods|odp|one)$/i;
const cut = (s, n) => (String(s).length > n ? `${String(s).slice(0, n)}…` : String(s));

function rest(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(STOPPED); return; }
    const stop = () => { clearTimeout(timer); reject(STOPPED); };
    const timer = setTimeout(() => { signal?.removeEventListener('abort', stop); resolve(); }, ms);
    signal?.addEventListener('abort', stop, { once: true });
  });
}

/** A new conversation about one request. It survives pauses, corrections and approvals. */
function createSession({ text, lang = 'ar', memory = [], skills = [], method = null }) {
  return { lang, memory, skills, method, said: [text], log: [`user: ${text}`], approved: null, turns: 0, rejections: 0 };
}
function addMessage(session, text) { session.said.push(text); session.log.push(`user (new message, may correct the above): ${text}`); session.approved = null; session.rejections = 0; }

class Agent {
  /**
   * @param {{host, think:(o)=>Promise<string>, sight:()=>'text'|'full', findApp:(name:string)=>Promise<{name,id}>,
   *   shield?:{see:(fn)=>Promise, act:(fn)=>Promise}, roots?:string[], limits?:object, settle?:number}} o
   */
  constructor(o) {
    this.shield = { see: (fn) => fn(), act: (fn) => fn() };
    this.settle = 450;
    Object.assign(this, o, { limits: { ...LIMITS, ...o.limits } });
  }

  async look(signal, extra = {}) {
    const stalled = this.stalled ||= new Set();
    const obs = await this.shield.see(() => this.host.call('observe', { shot: this.sight() === 'full' ? 1 : 0, ...(stalled.size && { timeout: 2500 }), ...extra }, { signal }));
    // Excel can stop answering the accessibility tree while it works normally. Its cells are then read from Excel itself.
    if (!obs.slow || !/^excel$/i.test(obs.window?.process || '') || obs.elements.some((e) => e.role === 'DataItem')) return obs;
    const grid = await this.host.call('excel-grid', { window: obs.window.window }, { signal }).catch((e) => { if (signal?.aborted) throw e; return null; });
    if (!grid) return obs;
    stalled.add(obs.window.window);
    const first = Math.max(0, ...obs.elements.map((e) => e.id)) + 1, { path: file, sheet, window } = grid;
    return { ...obs, elements: [...obs.elements, ...grid.cells.map((c, i) => ({ id: first + i, role: 'DataItem', ...c, cell: { window, path: file, sheet, cell: c.name } }))] };
  }
  /** The listed control at a point, so a click by coordinates is judged like a click by id. */
  static at(obs, x, y) {
    const px = obs.area[0] + (x / 1000) * obs.area[2], py = obs.area[1] + (y / 1000) * obs.area[3];
    return obs.elements.filter((e) => e.box).filter(({ box: [l, t, w, h] }) => px >= l && px < l + w && py >= t && py < t + h).sort((a, b) => a.box[2] * a.box[3] - b.box[2] * b.box[3])[0];
  }
  subject(action, obs) {
    if (Number.isInteger(action.element)) return obs.elements.find((e) => e.id === action.element);
    if (action.type === 'click' && action.x !== undefined) return Agent.at(obs, action.x, action.y);
    if (action.type === 'type') return obs.elements.find((e) => /focused/.test(e.state || '') && ['Edit', 'ComboBox', 'Document', 'DataItem'].includes(e.role));
    return undefined;
  }
  /** Identifies what was approved: the same act on the same control in the same program. */
  static mark(action, element, obs) {
    const { type, keys, text, url, path: file, name } = action;
    return JSON.stringify([type, keys, text, url, file, name, element?.role, element?.name, obs.window?.process]);
  }
  label(action, element, obs, lang) {
    const ar = lang === 'ar', name = element?.name ? `«${cut(element.name, 50)}»` : '';
    const where = name || (ar ? 'في النافذة' : 'in the window');
    return {
      open_app: () => (ar ? `فتح ${action.name}` : `Open ${action.name}`),
      open_url: () => (ar ? `فتح ${cut(action.url, 70)}` : `Open ${cut(action.url, 70)}`),
      open_file: () => (ar ? `فتح ${path.basename(action.path)}` : `Open ${path.basename(action.path)}`),
      find_files: () => (ar ? `البحث عن ملف «${action.query}»` : `Look for a file “${action.query}”`),
      focus_window: () => (ar ? 'الانتقال إلى نافذة أخرى' : 'Switch window'),
      click: () => (ar ? `النقر ${name ? `على ${name}` : where}` : `Click ${where}`),
      type: () => (ar ? `كتابة «${cut(action.text, 60)}»${name ? ` في ${name}` : ''}` : `Type “${cut(action.text, 60)}”${name ? ` in ${name}` : ''}`),
      key: () => (ar ? `الضغط على ${action.keys}` : `Press ${action.keys}`),
      scroll: () => (ar ? 'التمرير' : 'Scroll'), drag: () => (ar ? 'الرسم أو السحب بالمؤشر' : 'Draw or drag'),
      read: () => (ar ? `قراءة ${name}` : `Read ${name}`), wait: () => (ar ? 'الانتظار' : 'Wait')
    }[action.type]();
  }

  async perform(action, obs, signal) {
    const window = obs.window?.window || 0;
    const point = (x, y) => ({ x: Math.round(obs.area[0] + (x / 1000) * obs.area[2]), y: Math.round(obs.area[1] + (y / 1000) * obs.area[3]) });
    const cell = Number.isInteger(action.element) && obs.elements?.find((e) => e.id === action.element)?.cell;
    if (cell) {
      if (action.type === 'read') return `text: ${JSON.stringify((await this.host.call('excel-read', { ...cell, cells: [cell.cell] }, { signal }))[0])}`;
      await this.host.call('excel-select', cell, { signal });
      if (action.type === 'click') { if (action.button === 'right') await this.host.call('key', { window, keys: 'shift+f10' }, { signal }); return 'ok'; }
      action = { ...action, element: undefined, clear: undefined }; // typing into a selected cell replaces it
    }
    const spot = Number.isInteger(action.element) ? { element: action.element } : action.x !== undefined ? point(action.x, action.y) : null;
    const call = (cmd, args, o) => this.host.call(cmd, args, { signal, ...o });
    const act = (cmd, args, o) => this.shield.act(() => call(cmd, args, o));
    switch (action.type) {
      case 'open_app': {
        const app = await this.findApp(action.name);
        return this.launch('explorer.exe', `"shell:AppsFolder\\${app.id}"`, signal, app.name);
      }
      case 'open_url': return this.launch(new URL(action.url).href, '', signal);
      case 'open_file': return this.launch(this.safePath(action.path), '', signal);
      case 'find_files': {
        const found = await findFiles(action.query, { roots: this.roots, signal });
        return found.matches.length ? `found: ${found.matches.slice(0, 12).join(' | ')}` : 'no file or folder has that name';
      }
      case 'focus_window': await call('focus', { window: action.window }); return 'ok';
      case 'click': await act('click', { window, ...spot, button: action.button, count: action.count }); return 'ok';
      case 'type': await act('type', { window, ...spot, text: action.text, clear: action.clear ? 1 : 0, enter: action.enter ? 1 : 0 }, { timeout: 30000 + action.text.length * 40 }); return 'ok';
      case 'key': await call('key', { window, keys: action.keys }); return 'ok';
      case 'scroll': await act('scroll', { window, ...(spot || point(500, 500)), amount: Math.round(action.amount) }); return 'ok';
      case 'drag': await act('drag', { window, points: action.points.map(([x, y]) => { const p = point(x, y); return [p.x, p.y]; }) }, { timeout: 60000 }); return 'ok';
      case 'read': return `text: ${JSON.stringify(cut(await call('read', { element: action.element }), 6000))}`;
      case 'wait': await rest(Math.min(8000, Math.max(100, action.ms)), signal); return 'ok';
    }
    throw fail('bad_action');
  }
  /** Files in the user's own folders with this name. */
  async findFile(name, signal) { return (await findFiles(path.basename(name).replace(/\.\w+$/, ''), { roots: this.roots, signal })).matches; }
  safePath(wanted) {
    const file = path.resolve(wanted), home = path.resolve(os.homedir());
    const inside = [home, process.env.OneDrive, ...(this.roots || [])].filter(Boolean).some((r) => { const rel = path.relative(path.resolve(r), file); return !rel.startsWith('..') && !path.isAbsolute(rel); });
    if (!inside) throw fail('path_not_allowed', 'Only files in the user\'s own folders are opened');
    if (!fs.existsSync(file)) throw fail('file_not_found', 'That file does not exist');
    if (!fs.statSync(file).isDirectory() && !OPENABLE.test(file)) throw fail('path_not_allowed', 'Only documents, pictures, media and folders are opened, never programs');
    return file;
  }
  /**
   * Starts something and waits for its window. Windows often opens it behind the current one,
   * so a window that is new, or whose title changed, is brought to the front here.
   */
  async launch(file, args, signal, name) {
    const list = () => this.host.call('windows', {}, { signal });
    const before = new Map((await list()).map((w) => [w.window, w.title]));
    await this.host.call('start', { file, arguments: args }, { signal });
    for (const end = Date.now() + 15000; Date.now() < end;) {
      await rest(300, signal);
      const now = (await list()).filter((w) => !w.minimized);
      const opened = now.find((w) => !before.has(w.window)) || now.find((w) => before.get(w.window) !== w.title && (!name || w.app.toLowerCase().includes(name.toLowerCase())));
      if (!opened) continue;
      await rest(900, signal); // splash screens are replaced by the real window
      const settled = (await list()).find((w) => w.window === opened.window) || (await list()).find((w) => !before.has(w.window));
      if (!settled) continue;
      await this.host.call('focus', { window: settled.window }, { signal });
      await this.loaded(signal);
      return `ok, now in front: ${settled.app} ${JSON.stringify(settled.title)}`;
    }
    return `started${name ? ` ${name}` : ''}, but no new window appeared; it may already be open in another window`;
  }

  /** A new window shows its frame before its contents. Waits until two looks in a row agree, for a few seconds at most. */
  async loaded(signal, limit = 8000) {
    let last = null;
    for (const end = Date.now() + limit; Date.now() < end; await rest(450, signal)) {
      const o = await this.host.call('observe', { max: 400 }, { signal });
      if (o.slow && /^excel$/i.test(o.window?.process || '')) return; // it will not get quicker by waiting
      const now = o.slow ? null : JSON.stringify([o.window?.window, o.window?.title, o.elements.length]);
      if (now && now === last && o.elements.length > 3) return;
      last = now;
    }
  }

  async decide(session, obs, signal) {
    const text = prompt.system(session.lang) + (session.method ? prompt.METHOD : session.skills.length ? prompt.SKILLS : '');
    return parseDecision(await this.think({ system: text, user: prompt.turn(session, obs), image: obs.shot, signal }));
  }
  /** A second, separate look at the finished screen. The acting model's own claim is not enough. */
  async verify(session, message, signal) {
    const obs = await this.look(signal);
    const user = `REQUEST: ${session.said.join('\n then: ')}\n\nWHAT WAS DONE\n${session.log.slice(-25).join('\n')}\n\nASSISTANT'S CLAIM: ${message}\n\n${prompt.screen(obs)}`;
    try {
      const r = JSON.parse(await this.think({ system: prompt.judge(session.lang), user, image: obs.shot, signal }));
      return { achieved: [true, false].includes(r.achieved) ? r.achieved : null, evidence: cut(r.evidence || '', 400), missing: r.missing ? cut(r.missing, 400) : null };
    } catch (e) {
      if (signal?.aborted) throw STOPPED;
      return { achieved: null, evidence: '', missing: null };
    }
  }

  /**
   * Runs until the request is finished, or the user is needed. Safe to call again on the same
   * session: it always starts by looking at the screen as it is now.
   */
  async run(session, { signal, onStep = () => {}, onSay = () => {} } = {}) {
    const guard = () => { if (signal?.aborted) throw STOPPED; };
    const end = Date.now() + this.limits.ms;
    let invalid = 0, repeats = 0, last = '';
    try {
      for (let turn = 0; turn < this.limits.turns && Date.now() < end; turn++) {
        guard();
        const obs = await this.look(signal);
        guard();
        const approved = session.approved;
        let decision;
        if (approved) {
          // The approved act runs as approved, if its control is still the only one that matches.
          session.approved = null;
          const { action } = approved;
          const same = obs.elements.filter((e) => Agent.mark(action, e, obs) === approved.mark);
          const ready = approved.element ? same.length === 1 : Agent.mark(action, undefined, obs) === approved.mark;
          if (!ready) { session.log.push('note: the user approved the last action, but the screen changed, so it was not carried out. Decide again.'); continue; }
          decision = { say: null, finish: null, actions: [approved.element ? { ...action, element: same[0].id, x: undefined, y: undefined } : action], approved: true };
        } else decision = await this.decide(session, obs, signal);
        guard();
        session.turns++;

        if (decision.error) {
          if (++invalid >= this.limits.invalid) return { status: 'failed', code: 'model_confused', detail: decision.error };
          session.log.push(`note: your last reply was rejected. ${decision.error}`);
          continue;
        }
        invalid = 0;
        if (decision.say) onSay(decision.say);

        if (decision.finish) {
          const f = decision.finish;
          if (f.status === 'ask') { session.log.push(`you asked: ${f.message}`); return { status: 'ask', message: f.message, options: f.options }; }
          if (f.status === 'cannot') return { status: 'failed', code: 'cannot', message: f.message };
          if (f.status === 'skill') {
            if (!session.method && session.skills.some((s) => s.id === f.skill)) return { status: 'skill', skill: f.skill, values: f.values };
            session.log.push('note: there is no such saved skill. Do the task yourself.');
            continue;
          }
          const open = session.method ? session.method.steps.filter((s) => s.required && !session.method.covered[s.id]) : [];
          if (open.length && session.rejections++ < this.limits.rejections) {
            session.log.push(`note: not finished. These required method steps were not carried out: ${open.map((s) => s.id).join(', ')}.`);
            continue;
          }
          const check = await this.verify(session, f.message, signal);
          guard();
          if (check.achieved === false && session.rejections++ < this.limits.rejections) {
            session.log.push(`note: a check of the screen says this is not finished: ${check.missing || check.evidence}. Continue.`);
            continue;
          }
          if (check.achieved === false) return { status: 'failed', code: 'not_achieved', message: check.missing || check.evidence, check };
          return { status: 'done', message: f.message, check, method: this.fidelity(session.method) };
        }

        const signature = JSON.stringify([decision.actions, obs.window?.title, obs.elements.length]);
        repeats = signature === last ? repeats + 1 : 0;
        last = signature;
        if (repeats >= this.limits.stuck) return { status: 'failed', code: 'no_progress' };
        if (repeats) session.log.push('note: you just tried exactly this and nothing changed. Use a different way.');

        for (const [nth, action] of decision.actions.entries()) {
          guard();
          const element = this.subject(action, obs);
          if (Number.isInteger(action.element) && !element) { session.log.push(`note: there is no element ${action.element} on the screen now.`); break; }
          // After an earlier act in this batch the focus may have moved, so typing names a field only if the model did.
          const named = nth && action.type === 'type' && !Number.isInteger(action.element) ? null : element;
          const label = this.label(action, named, obs, session.lang);
          const verdict = decision.approved ? { verdict: 'ok' } : rule(action, { element, window: obs.window, desktop: obs.desktop });
          if (verdict.verdict === 'deny') { onStep({ label, status: 'refused' }); session.log.push(`did not: ${label}. Not allowed (${verdict.code}). Never try it another way.`); break; }
          if (verdict.verdict === 'confirm') {
            return { status: 'confirm', label, reason: action.risk || null, target: obs.window?.title || '', pending: { action, element: !!element, mark: Agent.mark(action, element, obs) } };
          }
          const done = onStep({ label, status: 'active' }) || (() => {});
          try {
            const result = await this.perform(action, obs, signal);
            this.cover(session.method, action, element);
            done('done');
            session.log.push(`did: ${label}${action.step ? ` [${action.step}]` : ''} -> ${result}`);
          } catch (e) {
            if (e === STOPPED || signal?.aborted || e.code === 'cancelled') { done('stopped'); session.log.push(`interrupted during: ${label}`); throw STOPPED; }
            done('failed');
            if (e.code === 'native_unavailable') throw e;
            session.log.push(`failed: ${label} -> ${e.code || 'error'}: ${cut(e.message, 200)}${e.candidates ? ` (${e.candidates.join(', ')})` : ''}`);
            break;
          }
          await rest(['type', 'key', 'read', 'wait', 'find_files'].includes(action.type) ? this.settle / 3 : this.settle, signal);
        }
      }
      return { status: 'failed', code: 'too_long' };
    } catch (e) {
      if (e === STOPPED || signal?.aborted) return { status: 'stopped' };
      return { status: 'failed', code: e.code || 'error', detail: e.message };
    }
  }

  // ---- taught methods -------------------------------------------------------------------
  cover(method, action, element) {
    const step = method?.steps.find((s) => s.id === action.step);
    if (!step) return;
    const kind = { open: ['open_app', 'open_file', 'open_url', 'focus_window'], click: ['click', 'key'], fill: ['type', 'key'], press: ['key', 'type', 'click'], drag: ['drag'] }[step.action];
    if (!kind.includes(action.type)) return; // a wait or a read does not carry out a step
    const same = step.action === 'open' || step.action === 'drag' || (step.action === 'press' ? (action.keys || (action.enter && 'enter') || '').toLowerCase() === step.key : !!element && (element.name === step.target.name || (!!step.target.id && element.key === step.target.id)));
    if (method.covered[step.id] !== 'same') method.covered[step.id] = same ? 'same' : 'adapted';
  }
  fidelity(method) {
    if (!method) return null;
    const of = (kind) => method.steps.filter((s) => method.covered[s.id] === kind).map((s) => s.id);
    return { same: of('same'), adapted: of('adapted'), skipped: method.steps.filter((s) => !method.covered[s.id]).map((s) => s.id) };
  }
}
module.exports = { Agent, createSession, addMessage, STOPPED, rest };
