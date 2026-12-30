'use strict';
// The complete set of things a model may propose. Anything else is rejected before it runs.
const num = (v) => typeof v === 'number' && Number.isFinite(v);
const text = (v, max) => typeof v === 'string' && v.length <= max;
const unit = (v) => num(v) && v >= 0 && v <= 1000;
const place = (a) => Number.isInteger(a.element) || (unit(a.x) && unit(a.y));

const RULES = {
  open_app: (a) => text(a.name, 100) && a.name.trim(),
  open_url: (a) => text(a.url, 2000) && /^https?:\/\/[^\s"]+$/i.test(a.url),
  open_file: (a) => text(a.path, 400) && a.path.trim(),
  find_files: (a) => text(a.query, 200) && a.query.trim(),
  focus_window: (a) => num(a.window),
  click: place,
  type: (a) => text(a.text, 8000) && (a.text.length > 0 || a.clear),
  key: (a) => text(a.keys, 40) && /^[a-z0-9`\-=[\]\\;',./+ ]+$/i.test(a.keys),
  scroll: (a) => num(a.amount) && a.amount !== 0,
  drag: (a) => Array.isArray(a.points) && a.points.length >= 2 && a.points.length <= 120 && a.points.every((p) => Array.isArray(p) && p.length === 2 && p.every(unit)),
  read: (a) => Number.isInteger(a.element),
  wait: (a) => num(a.ms)
};
const KEYS = ['type', 'name', 'url', 'path', 'query', 'window', 'element', 'x', 'y', 'button', 'count', 'text', 'clear', 'enter', 'keys', 'amount', 'points', 'ms', 'step', 'risk'];

function clean(raw) {
  if (!raw || typeof raw !== 'object' || !Object.hasOwn(RULES, raw.type) || !RULES[raw.type](raw)) return null;
  const a = {};
  for (const k of KEYS) if (raw[k] !== undefined && raw[k] !== null && raw[k] !== false && raw[k] !== '') a[k] = raw[k];
  if (raw.type === 'type') a.text = raw.text;
  if (a.risk && typeof a.risk !== 'string') a.risk = 'flagged';
  if (a.step !== undefined) a.step = String(a.step);
  return a;
}

/** Turns a model reply into a decision, or says what is wrong with it. */
function parseDecision(raw) {
  let o = raw;
  if (typeof raw === 'string') {
    try { o = JSON.parse(raw.replace(/^\s*```(?:json)?|```\s*$/g, '')); } catch { return { error: 'The reply was not valid JSON.' }; }
  }
  if (Array.isArray(o)) o = o[0];
  if (!o || typeof o !== 'object') return { error: 'The reply was not a JSON object.' };
  const say = typeof o.say === 'string' && o.say.trim() ? o.say.trim().slice(0, 300) : null;
  const f = o.finish;
  if (f && typeof f === 'object' && ['done', 'ask', 'cannot', 'skill'].includes(f.status)) {
    if (f.status !== 'skill' && !(typeof f.message === 'string' && f.message.trim())) return { error: 'finish needs a message.' };
    return { say, actions: [], finish: {
      status: f.status, message: String(f.message || '').trim().slice(0, 1200), skill: typeof f.skill === 'string' ? f.skill : null,
      options: Array.isArray(f.options) ? f.options.filter((x) => typeof x === 'string' && x.trim()).slice(0, 5).map((x) => x.trim().slice(0, 100)) : [],
      values: f.values && typeof f.values === 'object' ? Object.fromEntries(Object.entries(f.values).filter(([, v]) => ['string', 'number'].includes(typeof v)).map(([k, v]) => [k, String(v).slice(0, 4000)])) : {}
    } };
  }
  const list = Array.isArray(o.actions) ? o.actions.slice(0, 6) : [];
  const actions = list.map(clean);
  const bad = actions.indexOf(null);
  if (bad >= 0) return { error: `Action ${bad + 1} is not one of the allowed shapes: ${JSON.stringify(list[bad]).slice(0, 200)}` };
  if (!actions.length) return { error: 'Give at least one action, or finish.' };
  return { say, actions, finish: null };
}
module.exports = { parseDecision };
