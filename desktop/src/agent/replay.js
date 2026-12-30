'use strict';
// Carries out a taught method without a model: each control is found again by what it is,
// wherever it is now, and typed values are read back. It stops rather than guess.
const { norm } = require('../core/text');
const { judge } = require('./policy');
const { STOPPED, rest } = require('./agent');
const { Sheet, isCell, isExcel, moved } = require('./sheet');

const fail = (code, detail) => Object.assign(new Error(detail || code), { code });

/** The one control that matches a taught target, or null. Position is only a tie-breaker between identical twins. */
function resolve(target, wanted, elements) {
  const name = norm(wanted ?? target.name);
  const role = elements.filter((e) => e.role === target.role && !/disabled/.test(e.state || ''));
  const byName = name ? role.filter((e) => norm(e.name) === name) : [];
  const byId = target.id && wanted === undefined ? role.filter((e) => e.key === target.id) : [];
  const both = byName.filter((e) => byId.includes(e));
  // A document or canvas is often unnamed, or named after the file, and there is only one.
  const only = ['Document', 'Pane', 'Custom', 'Image'].includes(target.role) && role.length === 1 ? role : [];
  for (const [set, by] of [[both, 'name and id'], [byName, 'name'], [byId, 'id'], [only, 'the only one of its kind']]) {
    if (set.length === 1) return { element: set[0], by };
    if (set.length > 1) return { several: set.length };
  }
  return null;
}

/**
 * @param {{agent, version, args, signal, onStep, approve?:(label)=>boolean, from?:number}} o
 * @returns {Promise<object>} done | stopped | failed | confirm (with the step to continue from)
 */
async function replay({ agent, version, args, signal, onStep = () => {}, from = 0, approved = false, lang = 'ar', request = '', state = { next: 0, checks: [], how: {} } }) {
  const { host } = agent;
  const sheet = version.steps.some(isCell) ? new Sheet({ agent, version, request, signal, state }) : null;
  const look = () => agent.shield.see(() => host.call('observe', { max: 1500, shot: 0 }, { signal }));
  const isHere = (obs, app) => obs.window && obs.window.process.toLowerCase() === app.toLowerCase();
  try {
    for (let i = from; i < version.steps.length; i++) {
      const step = version.steps[i], wanted = step.param ? args[step.param] : undefined;
      if (signal?.aborted) throw STOPPED;
      state.next = i;
      if (state.partial) return { status: 'failed', code: 'interrupted_midway', step: step.id };
      const spoken = { open: { type: 'open_app', name: step.target.appName || step.target.app }, click: { type: 'click' }, fill: { type: 'type', text: wanted ?? step.example ?? '' }, press: { type: 'key', keys: step.key || '' }, drag: { type: 'drag' } }[step.action];
      const cell = isCell(step);
      const named = { name: cell ? moved(step.target.name, sheet.shift) : step.action === 'click' && wanted !== undefined ? wanted : step.target.name };
      const done = onStep({ label: agent.label(spoken, named, null, lang), status: 'active', step: step.id }) || (() => {});
      try {
        const finish = (how) => { state.how[step.id] = how; state.next = i + 1; done('done'); };
        if (sheet && isExcel(step) && ['open', 'press'].includes(step.action)) {
          // The workbook is brought up by the first cell that needs it, so another one is never opened on the way.
          const ahead = version.steps.slice(i).find(isCell);
          if (step.action === 'open' && ahead) { await sheet.locate(ahead); await sheet.front(); finish('same'); continue; }
          // An entry is complete as soon as it is written, so the key that ended it in the lesson has nothing left to do.
          const before = version.steps[i - 1];
          if (/^(?:enter|tab)$/.test(step.key || '') && before?.action === 'fill' && isCell(before)) { finish('same'); continue; }
          if (step.action === 'press' && sheet.at) {
            const { window, desktop } = await sheet.front(), verdict = judge(spoken, { window, desktop });
            if (verdict.verdict === 'deny') throw fail(verdict.code, 'That is never done automatically');
            await host.call('key', { window: window.window, keys: step.key }, { signal });
            if (step.key === 'ctrl+s') { state.saved = await sheet.saved(); state.checks = [...state.checks.filter((c) => !c.saved), { step: step.id, saved: true, ok: state.saved }]; }
            finish('same');
            await rest(agent.settle, signal);
            continue;
          }
        }
        if (cell) {
          const verdict = judge(spoken, { element: { role: 'DataItem', name: named.name }, window: { process: step.target.app } });
          if (verdict.verdict === 'deny') throw fail(verdict.code, 'That is never done automatically');
          finish(await sheet.run(step, wanted));
          await rest(agent.settle / 3, signal);
          continue;
        }
        let obs = await look();
        if (step.action === 'open') {
          if (!isHere(obs, step.target.app) || (step.target.app.toLowerCase() === 'applicationframehost' && obs.window.title !== step.target.name)) {
            const other = obs.windows.find((w) => w.process.toLowerCase() === step.target.app.toLowerCase() && (step.target.app.toLowerCase() !== 'applicationframehost' || w.title === step.target.name));
            if (other) await host.call('focus', { window: other.window }, { signal });
            else {
              try { await agent.perform({ type: 'open_app', name: step.target.appName }, obs, signal); } catch (e) {
                if (e.code !== 'app_not_found') throw e;
                await agent.perform({ type: 'open_app', name: step.target.app }, obs, signal);
              }
            }
            await rest(600, signal);
            obs = await look();
            if (!isHere(obs, step.target.app)) throw fail('app_not_in_front', `${step.target.appName} did not come to the front`);
          }
          state.how[step.id] = 'same'; state.next = i + 1; done('done'); continue;
        }
        const needs = step.action === 'click' || step.action === 'drag' || step.action === 'fill';
        let hit = null;
        for (const end = Date.now() + (step.required ? 7000 : 1500); ;) {
          if (isHere(obs, step.target.app)) {
            if (!needs) break;
            hit = resolve(step.target, step.action === 'click' ? wanted : undefined, obs.elements);
            // The field may already hold the cursor under another name, as a grid cell does after Enter.
            if (!hit && step.action === 'fill') { const f = obs.elements.filter((e) => /focused/.test(e.state || '') && e.role === step.target.role && !step.target.name); if (f.length === 1) hit = { element: f[0], by: 'cursor' }; }
            if (hit?.element) break;
          }
          if (Date.now() > end) throw fail(!isHere(obs, step.target.app) ? 'app_not_in_front' : hit?.several ? 'target_ambiguous' : 'target_not_found', `${step.target.role} "${named.name}"`);
          await rest(400, signal);
          obs = await look();
        }
        const element = hit?.element, window = obs.window.window;
        const action = { ...spoken, ...(element && { element: element.id }) };
        const verdict = judge(action, { element, window: obs.window, desktop: obs.desktop });
        if (verdict.verdict === 'deny') throw fail(verdict.code, 'That is never done automatically');
        if (verdict.verdict === 'confirm' && !(approved && i === from)) { done('waiting'); return { status: 'confirm', label: agent.label(spoken, named, null, lang), target: obs.window.title, from: i }; }
        if (step.action === 'click') await agent.shield.act(() => host.call('click', { window, element: element.id, button: step.button, count: step.count || 1 }, { signal }));
        else if (step.action === 'press') await host.call('key', { window, keys: step.key }, { signal });
        else if (step.action === 'drag') await agent.shield.act(() => host.call('drag', { window, points: step.path.map(([x, y]) => [Math.round(element.box[0] + x * element.box[2]), Math.round(element.box[1] + y * element.box[3])]) }, { signal, timeout: 60000 }));
        else {
          const text = spoken.text;
          state.partial = element.role !== 'Edit'; // half-typed text must not be typed again on top
          await agent.shield.act(() => host.call('type', { window, element: element.id, text, clear: element.role === 'Edit' ? 1 : 0 }, { signal, timeout: 30000 + text.length * 40 }));
          state.partial = false;
          if (['Edit', 'ComboBox', 'Document'].includes(element.role)) {
            await rest(200, signal);
            const seen = await host.call('read', { element: element.id }, { signal }).catch(() => null);
            if (seen !== null) {
              const ok = norm(seen).includes(norm(text));
              state.checks.push({ step: step.id, ok });
              if (!ok && element.role === 'Edit') throw fail('value_mismatch', `"${named.name}" does not hold the typed value`);
            }
          } else state.cells = { ...state.cells, [element.name]: text };
        }
        state.next = i + 1;
        state.how[step.id] = hit?.by === 'name and id' || hit?.by === 'name' || !needs ? 'same' : 'adapted';
        done('done');
        await rest(agent.settle, signal);
      } catch (e) {
        if (e === STOPPED || signal?.aborted || e.code === 'cancelled') { done('stopped'); throw STOPPED; }
        if (!step.required && ['target_not_found', 'target_ambiguous'].includes(e.code)) { done('skipped'); continue; }
        done('failed');
        return { status: 'failed', code: e.code || 'error', detail: e.message, step: step.id };
      }
    }
    const read = sheet && Object.keys(state.written).length ? await sheet.verify(lang, state.saved) : null;
    if (read) state.checks.push(...read.checks);
    // Grid cells are read again at the end, because a cell only takes its value after Enter.
    const obs = state.cells ? await look() : null;
    for (const [name, text] of Object.entries(state.cells || {})) {
      const cell = obs.elements.find((e) => e.role === 'DataItem' && e.name === name);
      if (cell && !/^=/.test(text)) state.checks.push({ cell: name, ok: norm(cell.value || '').includes(norm(text)) || Number(cell.value) === Number(text) });
    }
    const wrong = state.checks.filter((c) => !c.ok);
    return { status: 'done', ...(read?.message && { message: wrong.some((c) => c.saved) ? `${read.message} ${lang === 'ar' ? 'لكن الملف ما انحفظ.' : 'But the file was not saved.'}` : read.message }), checks: state.checks, wrong, method: { same: ids(state, 'same'), adapted: ids(state, 'adapted'), skipped: version.steps.filter((s) => !state.how[s.id]).map((s) => s.id) } };
  } catch (e) {
    if (e === STOPPED || signal?.aborted) return { status: 'stopped' };
    return { status: 'failed', code: e.code || 'error', detail: e.message };
  }
}
const ids = (state, kind) => Object.keys(state.how).filter((k) => state.how[k] === kind);
module.exports = { replay, resolve };
