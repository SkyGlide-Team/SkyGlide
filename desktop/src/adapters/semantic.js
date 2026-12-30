'use strict';
/* global window, document, getComputedStyle, ShadowRoot */

/**
 * Runs INSIDE the target page (serialized with toString). It describes controls by
 * role, name and ancestry through open shadow roots, records trusted user events,
 * and resolves a recorded description back to exactly one live control.
 */
function installSemantic() {
  if (window.__skyglide) return true;
  const INTERACTIVE = new Set(['button', 'link', 'menuitem', 'textbox', 'checkbox', 'radio', 'tab', 'option', 'treeitem', 'combobox', 'searchbox']);
  const TEXT_INPUTS = new Set(['text', 'search', 'url', 'email', 'tel', '']);

  const roleOf = (el) => {
    const tag = el.localName;
    if (tag === 'input') {
      const type = (el.getAttribute('type') || '').toLowerCase();
      if (type === 'password') return 'secret';
      if (TEXT_INPUTS.has(type)) return 'textbox';
      if (type === 'checkbox' || type === 'radio') return type;
      return 'button';
    }
    if (tag === 'textarea') return 'textbox';
    const explicit = el.getAttribute('role');
    if (explicit) return INTERACTIVE.has(explicit) ? explicit : null;
    if (tag === 'button' || tag === 'cr-button' || tag === 'cr-icon-button') return 'button';
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    return null;
  };
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const nameOf = (el) => {
    const label = el.getAttribute('aria-label');
    if (clean(label)) return clean(label);
    const by = el.getAttribute('aria-labelledby');
    if (by) {
      const t = by.split(/\s+/).map((id) => el.getRootNode().getElementById?.(id)?.textContent || '').join(' ');
      if (clean(t)) return clean(t);
    }
    if (el.labels && el.labels.length) return clean(el.labels[0].textContent);
    const isText = el.localName === 'input' || el.localName === 'textarea';
    if (!isText && clean(el.textContent)) return clean(el.textContent).slice(0, 120);
    return clean(el.getAttribute('title') || el.getAttribute('placeholder') || '');
  };
  const up = (n) => n.assignedSlot || n.parentNode || (n instanceof ShadowRoot ? n.host : null);
  const hostsOf = (el) => {
    const out = [];
    let root = el.getRootNode();
    while (root instanceof ShadowRoot) { out.unshift(root.host.localName); root = root.host.getRootNode(); }
    return out;
  };
  const containerOf = (el) => {
    for (let n = up(el); n; n = up(n)) {
      if (n.nodeType !== 1) continue;
      const role = n.getAttribute('role');
      if (n.localName === 'dialog' || role === 'dialog') return 'dialog';
      if (role === 'menu') return 'menu';
      if (role === 'toolbar') return 'toolbar';
    }
    return null;
  };
  const describe = (el) => ({ role: roleOf(el), name: nameOf(el), id: el.id || null, tag: el.localName, hosts: hostsOf(el), container: containerOf(el) });

  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    if (el.checkVisibility && !el.checkVisibility()) return false;
    return getComputedStyle(el).visibility !== 'hidden';
  };
  const all = (root, out) => {
    for (const el of root.querySelectorAll('*')) {
      out.push(el);
      if (el.shadowRoot) all(el.shadowRoot, out);
    }
    return out;
  };
  const contains = (outer, inner) => { for (let n = inner; n; n = up(n)) if (n === outer) return true; return false; };
  const hitTest = (el, x, y) => {
    let e = document.elementFromPoint(x, y);
    while (e && e.shadowRoot) {
      const n = e.shadowRoot.elementFromPoint(x, y);
      if (!n || n === e) break;
      e = n;
    }
    return !!e && (contains(el, e) || contains(e, el) && e.localName === el.localName);
  };

  const find = (t) => {
    let c = all(document, []).filter((el) => roleOf(el) === t.role && visible(el));
    let by = 'name';
    let m = t.name ? c.filter((el) => nameOf(el) === t.name) : [];
    if (!m.length && t.id) {
      // A translated or renamed label may still be the same control: same id in the same component.
      by = 'id';
      m = c.filter((el) => el.id === t.id && hostsOf(el).join() === (t.hosts || []).join());
    }
    const narrow = (fn) => { if (m.length > 1) { const n = m.filter(fn); if (n.length) m = n; } };
    narrow((el) => containerOf(el) === t.container);
    narrow((el) => hostsOf(el).join() === (t.hosts || []).join());
    narrow((el) => (el.id || null) === t.id);
    // A wrapper and its inner control with one label are the same target: keep the innermost.
    if (m.length > 1) m = m.filter((el) => !m.some((o) => o !== el && contains(el, o)));
    return { matches: m, by };
  };

  const queue = [];
  let recording = false;
  const actionable = (e) => {
    for (const n of e.composedPath()) if (n.nodeType === 1 && roleOf(n)) return n;
    return null;
  };
  const push = (action, el, extra) => queue.push({ t: Date.now(), action, target: describe(el), ...extra });
  const onClick = (e) => {
    if (!recording || !e.isTrusted) return;
    const el = actionable(e);
    if (!el) return;
    const role = roleOf(el);
    if (role === 'textbox' || role === 'secret') return; // focusing a field is implied by typing
    push('click', el);
  };
  const onInput = (e) => {
    if (!recording) return;
    const el = e.composedPath()[0];
    if (!el || el.nodeType !== 1 || roleOf(el) !== 'textbox') return;
    push('fill', el, { value: el.value });
  };
  const onKey = (e) => {
    if (!recording || !e.isTrusted || e.isComposing || (e.key !== 'Enter' && e.key !== 'Escape')) return;
    const el = actionable(e);
    if (el && roleOf(el) === 'textbox') push('press', el, { key: e.key });
  };
  window.addEventListener('click', onClick, true);
  window.addEventListener('input', onInput, true);
  window.addEventListener('keydown', onKey, true);

  window.__skyglide = {
    record(on) { recording = on; queue.length = 0; return true; },
    recording() { return recording; },
    drain() { return queue.splice(0); },
    resolve(t) {
      const { matches, by } = find(t);
      if (matches.length !== 1) return { count: matches.length };
      const el = matches[0];
      let r = el.getBoundingClientRect();
      if (r.top < 0 || r.left < 0 || r.bottom > window.innerHeight || r.right > window.innerWidth) {
        el.scrollIntoView({ block: 'center', inline: 'center' });
        r = el.getBoundingClientRect();
      }
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      return {
        count: 1, by, x, y, name: nameOf(el), value: el.value,
        disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true', hit: hitTest(el, x, y)
      };
    },
    focusAll(t) {
      const { matches } = find(t);
      if (matches.length !== 1) return false;
      matches[0].focus();
      if (matches[0].select) matches[0].select();
      return true;
    },
    selectedTree() {
      return all(document, []).filter((el) => el.getAttribute('role') === 'treeitem' && el.getAttribute('aria-selected') === 'true')
        .map((el) => el.getAttribute('aria-label') || '').filter(Boolean);
    }
  };
  return true;
}

module.exports = { installSource: `(${installSemantic.toString()})()` };
