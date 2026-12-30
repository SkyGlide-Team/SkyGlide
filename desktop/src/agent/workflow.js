'use strict';
// Learning by watching, for any desktop program: observed events -> a reviewable method.
// Steps name controls by role and name. Screen positions are never part of a method, except
// the shape of a drawing stroke, which is kept relative to the canvas it was drawn on.
const { norm, fold, literalAfter } = require('../core/text');
const { references, isCell } = require('./sheet');

const SHELL = /^(?:explorer|searchhost|searchapp|startmenuexperiencehost|shellexperiencehost|textinputhost|applicationframehost)$/i;
const ACTIONS = new Set(['open', 'click', 'fill', 'press', 'drag']);
const same = (a, b) => !!a && !!b && a.role === b.role && a.name === b.name && a.id === b.id && a.app === b.app;
const plainKey = /^(?:enter|tab|esc|delete|backspace|up|down|left|right|home|end|pageup|pagedown|space|insert|f\d+)$/;

function targetOf(e) {
  const el = e.el || {};
  // Generated ids change every time a program starts, so they identify nothing.
  const id = el.id && !/^[-\d]+$/.test(el.id) && !/[0-9a-f]{8}-/i.test(el.id) ? el.id : null;
  return { role: el.role || 'Window', name: el.name || '', id, hosts: el.hosts || [], app: e.win?.process || '', appName: (e.win?.app || '').replace(/\.exe$/i, ''), window: e.win?.title || '' };
}

// Inside a sheet these only move about or edit. What they did is known from the cells themselves.
const EDITING = /^(?:(?:ctrl\+|shift\+)*(?:enter|tab|up|down|left|right|home|end|pageup|pagedown|space|backspace|delete)|f2|f4|esc|alt\+=|alt\+enter|ctrl\+[vzydra]|ctrl\+shift\+[vl])$/;
const OWN_KEYS = /^ctrl\+(?:shift|alt)\+space$|^ctrl\+shift\+backspace$/; // SkyGlide's own shortcuts
// Ribbon commands and boxes whose whole effect is what ends up in a cell.
const ENTRY_TOOLS = /paste|لصق|autosum|جمع تلقائي|formula bar|شريط الصيغه|name box|مربع الاسم|insert function|ادراج داله|^enter$/;

/**
 * Turns what Excel said about its cells into plain events: one per edited cell, and the selection
 * a kept command worked on. Clicks and keys that only served those edits are dropped.
 */
function sheetEvents(events, notes) {
  if (!events.some((e) => ['cell', 'select', 'unread'].includes(e.event))) return events;
  const out = [], first = new Map();
  let selected = null, used = null, pending = null;
  const list = [...events].sort((a, b) => a.t - b.t);
  const place = (e, name, cell) => ({ role: 'DataItem', name, id: name, hosts: ['Grid', `Sheet ${e.place.sheet}`, e.place.book], cell: { book: e.place.book, path: e.place.path, sheet: e.place.sheet, ...cell } });
  /** A command such as Bold works on the selection, so the selection is part of the method. */
  const keep = (e) => {
    const key = selected && `${selected.place.path}|${selected.place.sheet}|${selected.cell}`;
    const whole = /^(?:ctrl\+[sopnwfh]|f12)$/.test(e.keys || ''); // about the file, not the selection
    if (selected && !whole && key !== used) out.push({ event: 'click', t: e.t, win: selected.win, el: place(selected, selected.cell), frame: e.frame });
    if (!whole) used = key;
    out.push(e);
  };
  list.forEach((e, i) => {
    const next = list.slice(i + 1);
    if (e.event === 'unread') { notes.push('cells_unread'); return; }
    if (e.event === 'select') { selected = e; return; }
    if (e.event === 'cell') {
      if (e.many) notes.push('cells_many');
      // The ribbon changed these by itself: the command is the step, unless entering something was all it did.
      if (e.cause === 'command' && !(pending && ENTRY_TOOLS.test(norm(pending.el?.name)))) return;
      if (pending && ENTRY_TOOLS.test(norm(pending.el?.name))) { const at = out.lastIndexOf(pending); if (at >= 0) out.splice(at, 1); }
      pending = null; used = null;
      for (const c of e.cells) {
        const key = `${e.place.path}|${e.place.sheet}|${c.cell}`, same = (x) => x.key === key;
        if (!first.has(key)) first.set(key, c.before);
        const undone = first.get(key) === c.formula, at = out.findLastIndex((x) => x.event === 'text' && x.key);
        if (undone) { for (let k = out.length - 1; k >= 0; k--) if (same(out[k])) out.splice(k, 1); continue; } // put back as it was
        if (at >= 0 && same(out[at])) out.splice(at, 1); // corrected before going on
        out.push({ event: 'text', key, t: e.t, win: e.win, frame: e.frame, text: c.formula, el: place(e, c.cell, { kind: c.kind, header: c.header || '', ...(c.kind === 'formula' && { formula: c.formula, r1c1: c.r1c1, refs: references(c.formula) }) }) });
      }
      return;
    }
    if (e.event === 'key' && OWN_KEYS.test(e.keys)) return;
    if (!e.grid) {
      const inExcel = /^excel$/i.test(e.win?.process || ''), into = next.find((n) => n.place);
      if (inExcel && e.event === 'click' && e.el?.role === 'TabItem' && into?.place.sheet === e.el.name) return; // the sheet is part of every cell step
      if (inExcel && e.event !== 'secret') { if (e.event === 'click') pending = e; keep(e); } else out.push(e);
      return;
    }
    if (e.event === 'key') {
      const copy = /^ctrl\+[cx]$/.test(e.keys);
      if (copy ? next.find((n) => n.event === 'key' && /^ctrl\+[cxv]$/.test(n.keys))?.win.process !== e.win.process && next.some((n) => n.keys === 'ctrl+v') : !EDITING.test(e.keys)) keep(e);
    } else if (e.event === 'click' && e.button === 'right' && selected) { out.push({ ...e, el: place(selected, selected.cell) }); used = null; }
  });
  return out;
}

/** Pure function of what was recorded; nothing here comes from a template. */
function learnWorkflow({ events: recorded = [] }) {
  const issues = [], notes = [], steps = [], events = sheetEvents(recorded, notes);
  let app = null;
  const add = (action, target, e, more = {}) => steps.push({ id: '', action, target, required: true, commit: false, provenance: 'observed', evidence: { t: e.t, file: e.frame }, ...(e.el?.cell && action !== 'open' && { cell: e.el.cell }), ...more });
  events.forEach((e, i) => {
    if (e.event === 'secret') { notes.push('secret_skipped'); return; }
    const t = targetOf(e);
    if (!t.app) return;
    const file = e.win.process;
    const taskbar = SHELL.test(file) && !/^applicationframehost$/i.test(file) && !(/^explorer$/i.test(file) && e.win.title && !/^(?:program manager)$/i.test(e.win.title));
    // Start menu and taskbar clicks were only a way to reach a program. Opening it is the step.
    if (taskbar && events.slice(i + 1).some((n) => n.win?.process && n.win.process !== file)) return;
    const identity = /^applicationframehost$/i.test(file) ? `${file}:${e.win.title}` : file;
    if (identity !== app) {
      app = identity;
      const name = /^applicationframehost$/i.test(file) ? e.win.title : t.appName;
      add('open', { role: 'Application', name, id: null, hosts: [], app: file, appName: name, window: '' }, e);
    }
    const last = steps.at(-1);
    if (e.event === 'click') {
      if (last?.action === 'click' && same(last.target, t) && last.button === (e.button === 'right' ? 'right' : undefined) && e.t - last.evidence.t < 600) { last.count = 2; return; }
      add('click', t, e, e.button === 'right' ? { button: 'right' } : {});
    } else if (e.event === 'text' || (e.event === 'key' && e.keys === 'ctrl+v' && e.value)) {
      const typed = e.event === 'text' ? e.text : e.value;
      if (last?.action === 'fill' && same(last.target, t) && e.event === 'text') { last.example += typed; return; }
      if (last?.action === 'click' && same(last.target, t) && !last.button && !last.count) steps.pop(); // typing goes to the control by itself
      add('fill', t, e, { example: typed });
    } else if (e.event === 'key') {
      if (last?.action === 'fill' && e.keys === 'space') { last.example += ' '; return; }
      add('press', t, e, { key: e.keys });
    } else if (e.event === 'drag') {
      const box = e.el?.box;
      if (!box || !box[2] || !box[3]) return;
      add('drag', t, e, { path: e.path.map(([x, y]) => [x, y].map((v, k) => Math.round(((v - box[k]) / box[k + 2]) * 1000) / 1000)) });
    }
  });
  while (steps.length && steps.at(-1).action === 'open') steps.pop(); // looked at, but nothing was done there
  steps.forEach((s, i) => { s.id = `s${i + 1}`; });
  if (!steps.length) issues.push('no_steps');

  // Typed text is taken as this time's value, and formulas as part of the method. The user decides in the review.
  const params = [];
  for (const s of steps) {
    if (s.action === 'fill' && s.cell?.kind !== 'formula' && !/^\s*[=+@]/.test(s.example) && s.example.trim()) {
      let p = params.find((x) => x.example === s.example);
      if (!p) { p = { name: `value${params.length + 1}`, label: labelFor(s), type: 'string', required: true, example: s.example, provenance: 'observed' }; params.push(p); }
      s.param = p.name;
    } else if (s.action === 'click' && !isCell(s)) {
      const p = params.find((x) => x.example.length > 1 && norm(x.example) === norm(s.target.name));
      if (p) s.param = p.name; // choosing the thing that was just named
    }
  }
  return { goal: 'workflow', app: 'desktop', issues, notes: [...new Set(notes)], steps, params, scope: null, effect: null, objective: '', route: routeOf(steps) };
}
const labelFor = (s) => {
  if (s.cell?.header) return s.cell.header.trim();
  const n = s.target.name.replace(/[:*]+\s*$/, '').trim();
  return n && n.length < 40 && s.target.role !== 'Document' && !/^[A-Z]{1,3}\d+$/.test(n) ? n : '';
};
const routeOf = (steps) => {
  const names = steps.filter((s) => s.action !== 'press' || !/^(?:enter|tab)$/.test(s.key)).map((s) => (s.action === 'press' ? s.key : s.target.name || s.target.role));
  return names.slice(0, 8).join(' → ') + (names.length > 8 ? ' → …' : '');
};

/** Adds a model's reading of the demonstration. It may label and group observed steps, never create them. */
function enrich(candidate, raw) {
  const c = JSON.parse(JSON.stringify(candidate));
  const o = typeof raw === 'string' ? JSON.parse(raw) : raw;
  const byId = new Map(c.steps.map((s) => [s.id, s]));
  if (typeof o.objective === 'string') c.objective = o.objective.trim().slice(0, 400);
  if (typeof o.name === 'string') c.suggestedName = o.name.trim().slice(0, 80);
  if (Array.isArray(o.values)) {
    const params = [], used = new Set();
    for (const v of o.values) {
      const steps = (Array.isArray(v?.steps) ? v.steps : []).map((id) => byId.get(id)).filter((s) => s && !used.has(s.id) && ['fill', 'click'].includes(s.action) && s.cell?.kind !== 'formula');
      const first = steps.find((s) => s.action === 'fill') || steps[0];
      if (!first) continue;
      const example = first.example ?? first.target.name, name = `value${params.length + 1}`;
      const match = steps.filter((s) => (s.example ?? s.target.name) === example); // one value, one text
      match.forEach((s) => used.add(s.id));
      params.push({ name, label: String(v.label || '').trim().slice(0, 60), type: 'string', required: true, example, provenance: 'model', on: match.map((s) => s.id) });
    }
    for (const s of c.steps) delete s.param;
    for (const p of params) { for (const id of p.on) byId.get(id).param = p.name; delete p.on; }
    c.params = params;
  }
  if (Array.isArray(o.optional)) for (const id of o.optional) if (byId.has(id)) byId.get(id).required = false;
  if (Array.isArray(o.notes)) for (const n of o.notes) if (byId.has(n?.step) && typeof n.note === 'string') byId.get(n.step).note = n.note.trim().slice(0, 300);
  c.understood = true;
  return c;
}

/** After a review edit: values follow the steps that use them. */
function syncParams(c, labels = {}) {
  const used = new Map();
  for (const s of c.steps) if (s.param && !used.has(s.param)) used.set(s.param, s);
  c.params = [...used].map(([name, s]) => {
    const old = c.params.find((p) => p.name === name);
    return { name, label: String(labels[name] ?? old?.label ?? '').trim().slice(0, 60), type: 'string', required: true, example: old?.example ?? s.example ?? s.target.name, provenance: old ? old.provenance : 'user-edited' };
  });
}

function validateWorkflow(v) {
  const p = [];
  if (!v.steps?.length) return ['no_steps'];
  const names = new Set((v.params || []).map((x) => x.name));
  for (const s of v.steps) {
    if (!ACTIONS.has(s.action)) p.push('unsupported_step');
    if (!s.target?.role || !s.target.app) p.push('weak_target');
    if (s.action === 'fill' && !s.param && typeof s.example !== 'string') p.push('unbound_text');
    if (s.action === 'press' && !s.key) p.push('unsupported_step');
    if (s.param && !names.has(s.param)) p.push('unbound_text');
  }
  return [...new Set(p)];
}

// ---- reuse ---------------------------------------------------------------------------
const STOP = new Set('سوي سوى لي ابي ابغي ابغا اريد نفذ نفذي جهز جهزي حضر حضري اعمل اعملي شغل شغلي استخدم مهاره المهاره بنفس طريقتي طريقه الطريقه المعتاده حق هذا هذي في من علي عن مع the a an my me for with using use run do prepare make please same way usual skill method this of in to and'.split(' '));
const words = (s) => norm(s).split(/[^\p{L}\p{N}]+/u).map((w) => w.replace(/^(?:وال|بال|لل|ال)(?=\S{3})/, '').replace(/(?:ات|ين|ون|ه|ي)$/, (m, at) => (at >= 3 ? '' : m))).filter((w) => w.length > 1 && !STOP.has(w));

/** Finds the taught method a request names, without a model. Null when none is clearly meant. */
function matchSkill(text, skills) {
  const said = norm(text), saidWords = new Set(words(text));
  const mine = /(?:طريقتي|علمتك|المعتاد|my (?:usual )?(?:way|method)|taught you|showed you|usual)/.test(said);
  const scored = skills.map((s) => {
    const full = [s.name, ...s.aliases].some((n) => norm(n).length > 3 && ` ${said} `.includes(` ${norm(n)} `));
    const best = Math.max(0, ...[s.name, ...s.aliases].map((n) => { const w = words(n); return w.length ? w.filter((x) => saidWords.has(x)).length / w.length : 0; }));
    return { skill: s, score: full ? 2 : best };
  }).filter((x) => x.score >= (mine ? 0.5 : 0.75)).sort((a, b) => b.score - a.score);
  if (!scored.length) return null;
  const top = scored.filter((x) => x.score === scored[0].score);
  // Sure enough to come before anything else: the word "skill", "my way", or a whole name that is not just one common word.
  const sure = mine || /(?:^|\s)(?:ال|ب|بال)?مهار(?:ه|تي)(?=\s|$)|\bskill\b/.test(said) || (top[0].score === 2 && norm(top[0].skill.name).includes(' '));
  return top.length === 1 ? { skill: top[0].skill, sure } : { several: top.map((x) => x.skill), sure };
}

/** Values the request states outright: «label: value», or quoted in order. */
function bindLocal(params, text) {
  const values = {}, folded = fold(text);
  for (const p of params) {
    const label = norm(p.label);
    if (!label) continue;
    const at = folded.text.search(new RegExp(`(?:^|\\s|و)(?:ال)?${label.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\s*(?:[:=]|هو|هي|يكون|is|to)?\\s+\\S`));
    if (at < 0) continue;
    const start = folded.text.indexOf(label, at) + label.length;
    const skip = /^\s*(?:[:=]|هو |هي |يكون |is |to )?\s*/.exec(folded.text.slice(start))[0].length;
    let value = literalAfter(text, folded, start + skip);
    // Stop where the next named value begins.
    for (const q of params) { const l = norm(q.label); if (!l || q === p) continue; const f = fold(value), k = f.text.search(new RegExp(`[\\s،,]+و?(?:ال)?${l}(?=[\\s:=])`)); if (k > 0) value = value.slice(0, f.map[k]); }
    if (value.trim()) values[p.name] = value.trim();
  }
  const open = params.filter((p) => !(p.name in values));
  const quoted = [...text.matchAll(/"([^"]+)"|«([^»]+)»|“([^”]+)”/g)].map((m) => m[1] || m[2] || m[3]).filter((q) => !Object.values(values).includes(q));
  if (open.length && quoted.length === open.length) open.forEach((p, i) => { values[p.name] = quoted[i]; });
  else if (open.length === params.length && !quoted.length) {
    // Spoken lists have no quotes: "بالقيم يناير و 950", "with the values January and 950".
    const at = /(?:^|\s)(?:ب?ال?قيم(?:ه|تين)?|with (?:the )?values?)\s*:?\s+/.exec(folded.text);
    const parts = at ? text.slice(folded.map[at.index + at[0].length]).split(/\s*[،,؛;]\s*(?:و\s*(?=[\d٠-٩]|\s))?|\s+و(?:\s+|(?=[\d٠-٩]))|\s+and\s+/i).map((x) => x.replace(/[.!؟?]+$/, '').trim()).filter(Boolean) : [];
    if (parts.length === open.length) open.forEach((p, i) => { values[p.name] = parts[i]; });
  }
  return values;
}
module.exports = { learnWorkflow, enrich, syncParams, validateWorkflow, matchSkill, bindLocal, routeOf };
