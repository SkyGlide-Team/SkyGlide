'use strict';
/* global I18N, sky */
/* exported UI */
const UI = (() => {
  let state = null;
  const lang = () => state?.settings.lang || 'ar';
  const t = (key) => (I18N[key] ? I18N[key][lang() === 'ar' ? 0 : 1] : key);
  const msg = (code) => t(I18N[`msg.${code}`] ? `msg.${code}` : 'msg.error');

  /** h('button.primary', {onclick}, ...children). Text always goes in as text nodes. */
  function h(spec, props = {}, ...kids) {
    if (props === null || typeof props !== 'object' || props instanceof Node || Array.isArray(props)) { kids.unshift(props); props = {}; }
    const [tag, ...cls] = spec.split('.');
    const e = document.createElement(tag || 'div');
    if (cls.length) e.className = cls.join(' ');
    for (const [k, v] of Object.entries(props)) {
      if (v === undefined || v === null || v === false) continue;
      if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
      else if (k === 'value' || k === 'checked' || k === 'disabled') e[k] = v;
      else if (k === 'testid') e.dataset.testid = v;
      else e.setAttribute(k, v === true ? '' : v);
    }
    e.append(...kids.flat(3).filter((k) => k !== null && k !== undefined && k !== false).map((k) => (k instanceof Node ? k : String(k))));
    return e;
  }
  /** A user value or identifier, isolated so mixed scripts keep their own order. */
  const lit = (v) => h('bdi.lit', { dir: 'auto' }, v);
  const ltr = (v) => h('bdi.lit', { dir: 'ltr' }, v);

  /** Interrupts act on press, so a re-render between press and release cannot swallow them. */
  const urgent = (spec, props, fn, ...kids) => h(spec, {
    ...props, onpointerdown: (e) => { if (e.button === 0) fn(); }, onclick: (e) => { if (e.detail === 0) fn(); }
  }, ...kids);

  const PATHS = {
    mic: 'M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM6 11a6 6 0 0 0 12 0M12 17v4', wave: 'M3 10v4M7 7v10m5-14v18m5-14v10m4-7v4', send: 'M12 19V5M6 11l6-6 6 6', stop: 'M7 7h10v10H7z', pause: 'M9 6v12M15 6v12', play: 'M8 5l11 7-11 7z',
    x: 'M6 6l12 12M18 6L6 18', cap: 'M3 9l9-5 9 5-9 5zM7 12v5c3 2 7 2 10 0v-5', window: 'M4 5h16v14H4zM4 9h16', home: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z', book: 'M5 4h4v16H5zM11 4h4v16h-4zM17 5l3 14',
    clock: 'M12 8v5l3 2M12 3a9 9 0 1 0 .01 0', shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4', sliders: 'M4 8h10M18 8h2M4 16h2M10 16h10M16 6v4M8 14v4', check: 'M5 12l5 5 9-10', warn: 'M12 4l9 16H3zM12 10v4M12 17v.5', plus: 'M12 5v14M5 12h14'
  };
  function icon(name) {
    const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('class', 'icon');
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', PATHS[name]); s.append(p);
    return s;
  }

  const TONE = { completed: 'good', stopping: 'warn', verified: 'good',mismatch: 'bad', blocked: 'bad', uncertain: 'warn', clarify: 'warn', paused: 'warn', approval: 'brand', running: 'info', verifying: 'info', stopped: 'sub', cancelled: 'sub', understanding: 'info' };
  const GLYPH = { completed: 'check', stopping: 'stop', verified: 'check',mismatch: 'warn', blocked: 'warn', uncertain: 'warn', clarify: 'warn', paused: 'pause', running: 'play', verifying: 'shield', approval: 'shield' };
  const badge = (s) => h(`span.badge.${TONE[s] || 'sub'}`, { testid: 'status', 'data-state': s }, icon(GLYPH[s] || 'clock'), t(`state.${s}`));

  const value = (k, v) => (k === 'highlight_style' ? h('span', t(`style.${v}`)) : k === 'folder_name' ? lit(v) : ltr(v));
  const row = (k, ...v) => h('div.row', h('span.k', k), h('span.v', ...v));
  const argRows = (args) => Object.entries(args).map(([k, v]) => row(t(`param.${k}`), value(k, v)));

  function planCard(task) {
    const p = task.plan, s = p.target.summary;
    if (task.agent) return p.workflow
      ? h('section.plan', { testid: 'plan' }, row(t('method'), lit(task.skillName), ' ', h('small', `${t('version')} ${task.versionN}`)), row(t('steps'), ltr(p.route)),
        p.params.map((x) => row(lit(x.label || x.name), lit(p.args[x.name]))))
      : h('section.plan', { testid: 'plan' }, h('p.message', t('confirm_needed')), row(t('steps'), lit(p.route)), p.target.title ? row(t('target'), lit(p.target.title)) : null, p.reason ? row(t('reason'), lit(p.reason)) : null);
    if (task.directPlan) return h('section.plan', { testid: 'plan' },
      row(t('target'), lit(task.directPlan.app)), row(t('steps'), lit(task.directPlan.description)));
    return h('section.plan', { testid: 'plan' },
      row(t('method'), lit(task.skillName), ' ', h('small', `${t('version')} ${task.versionN}`)),
      p.route ? row(t('steps'), ltr(p.route)) : null,
      row(t('target'), t(`app.${task.app}`), p.target.parentTitle ? [' · ', ltr(p.target.parentTitle)] : null),
      argRows(p.args),
      s ? [row(t('matching'), ltr(`${s.matching.length} / ${s.numeric}`)), s.equal.length ? row(t('equal'), ltr(s.equal.join(', '))) : null,
        s.nonNumeric.length ? h('p.note.warn', t('text_cells'), ' ', ltr(s.nonNumeric.join(', '))) : null] : null,
      row(t('effect'), task.app === 'excel' ? t('effect_excel') : [t('effect_folder'), ' «', lit(p.args.folder_name), '»']));
  }
  function verificationCard(v) {
    if (v.app === 'desktop') return h('section.verify', { testid: 'verification' },
      h('p.message', lit(v.detail || t(`state.${v.status}`))), v.evidence ? row(t('evidence'), lit(v.evidence)) : null,
      v.method ? row(t('method_kept'), `${v.method.same.length} ${t('steps_same')}`, v.method.adapted.length ? ` · ${v.method.adapted.length} ${t('steps_adapted')}` : '', v.method.skipped.length ? ` · ${v.method.skipped.length} ${t('steps_skipped')}` : '') : null);
    if (v.app === 'excel') {
      const r = v.observed.rules?.[0];
      return h('section.verify', { testid: 'verification' },
        row(t('expected'), ltr(`${v.expected.worksheet}!${v.expected.range} > ${v.expected.threshold}`)),
        row(t('observed'), r ? ltr(`${r.worksheet}!${r.range} ${r.operator === 'greaterThan' ? '>' : r.operator} ${r.formulae?.[0]}`) : t('none')),
        v.observed.matching ? row(t('matching'), ltr(v.observed.matching.join(', ') || '0')) : null,
        v.observed.equalExcluded?.length ? row(t('equal'), ltr(v.observed.equalExcluded.join(', '))) : null,
        row(t('evidence'), h('small', ltr(v.path))));
    }
    const list = v.observed?.newFolders;
    return h('section.verify', { testid: 'verification' },
      v.expected ? row(t('expected'), lit(v.expected.title), ' · ', ltr(v.expected.parentTitle)) : null,
      row(t('observed'), list?.length ? list.map((f) => [lit(f.title), ' · ', ltr(f.parentTitle)]) : t('none')),
      (v.channels || []).map((c) => row(c.ok ? '✓' : '✗', h('small', ltr(c.source), c.independent ? ` (${t('independent')})` : ''))));
  }
  const traceList = (task) => h('ol.trace', { testid: 'trace' }, task.trace.map((s) => h(`li.${s.status}`, { 'data-name': s.name },
    h('span', s.action === 'desktop' ? lit(s.name) : [t(`action.${s.action}`), ' ', ltr(s.name)]), s.value ? [' ← ', lit(s.value)] : null, s.commit ? h('small', ` ${t('commit_step')}`) : null)));

  /** The one task view used by both the floating assistant and the workspace. */
  function taskCard(st, { onModify, compact } = {}) {
    const task = st.task;
    if (!task || !task.state) return null;
    const m = task.message;
    const btn = (spec, id, label, fn, extra) => h(`button.${spec}`, { type: 'button', testid: id, onclick: fn, ...extra }, label);
    return h('article.card.task', { 'data-state': task.state, 'data-app': task.app || '' },
      h('header', badge(task.state), h('span.say', lit(task.utterances[task.utterances.length - 1].text))),
      task.say && task.state === 'running' ? h('p.saying', { testid: 'say' }, icon('play'), lit(task.say)) : null,
      m && !(task.agent && task.state === 'blocked' && task.verification?.say) ? h('p.message', { testid: 'message', 'data-code': m.code }, m.text ? lit(m.text) : msg(m.code), m.detail && !compact ? h('small', ltr(m.detail)) : null) : null,
      task.state === 'clarify' && task.missing?.options ? h('div.choices', task.missing.options.map((o) => btn('ghost', `choice-${o.id}`, o.label ? [lit(o.label), o.route ? h('small', ltr(o.route)) : null] : t(`choice.${o.id}`),
        () => sky.invoke('task:choose', { slot: task.missing.slot, id: o.id })))) : null,
      task.state === 'clarify' && task.missing?.slot === 'workbook' ? btn('ghost', 'pick-file', t('pick_file'), async () => {
        const name = await sky.invoke('excel:pick'); if (typeof name === 'string') sky.invoke('task:choose', { slot: 'workbook', id: name });
      }) : null,
      task.plan && task.state === 'approval' ? planCard(task) : null,
      task.trace.length && ['running', 'stopping', 'paused', 'verifying', 'verified', 'completed', 'mismatch', 'uncertain', 'blocked', 'stopped'].includes(task.state) && !(compact && task.verification) ? traceList(task) : null,
      task.verification ? verificationCard(task.verification) : null,
      h('footer',
        task.can.approve ? [btn('ghost', 'cancel', t('cancel'), () => sky.invoke('task:cancel')), btn('ghost', 'modify', t('modify'), onModify),
          btn('primary', 'approve', t('approve'), () => sky.invoke('task:approve', task.plan.token))] : null,
        task.can.pause ? urgent('button.ghost', { type: 'button', testid: 'pause' }, () => sky.invoke('task:pause'), icon('pause'), t('pause')) : null,
        task.can.resume ? btn('ghost', 'resume', t('resume'), () => sky.invoke('task:resume')) : null,
        task.can.stop && !task.can.approve ? urgent('button.danger', { type: 'button', testid: 'stop' }, () => sky.invoke('task:stop'), icon('stop'), t('stop')) : null,
        task.verification?.output ? btn('ghost', 'open-output', t('open_file'), () => sky.invoke(task.app === 'desktop' ? 'desktop:output' : 'excel:output', task.id)) : null,
        !task.can.stop && !task.committing ? btn('ghost', 'clear', t('close'), () => sky.invoke('task:clear')) : null));
  }

  // ---- press-to-talk: the clip is transcribed into the box for review, never auto-sent -------------
  let mic = null; // { phase: 'starting'|'listening'|'transcribing', recorder, stream }
  const listening = () => !!mic;
  const voiceReady = () => !!state?.provider.enabled;
  /** Drop the clip or the pending transcript. A result that arrives later is ignored. */
  function cancelVoice(onChange) {
    const job = mic;
    if (!job) return false;
    mic = null;
    if (job.recorder?.state === 'recording') job.recorder.stop();
    job.stream?.getTracks().forEach((k) => k.stop());
    onChange();
    return true;
  }
  async function micToggle(onText, onError, onChange) {
    if (mic) {
      if (mic.phase === 'listening') mic.recorder.stop(); else if (mic.phase === 'starting') cancelVoice(onChange);
      return;
    }
    const job = mic = { phase: 'starting' };
    onChange();
    sky.invoke('input:onset');
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch {
      if (mic === job) { mic = null; onChange(); onError('mic_failed'); }
      return;
    }
    if (mic !== job) { stream.getTracks().forEach((k) => k.stop()); return; }
    const chunks = [], recorder = new MediaRecorder(stream);
    Object.assign(job, { phase: 'listening', recorder, stream });
    const limit = setTimeout(() => recorder.state === 'recording' && recorder.stop(), 60000);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      clearTimeout(limit);
      stream.getTracks().forEach((k) => k.stop());
      if (mic !== job) return;
      job.phase = 'transcribing'; onChange();
      let result;
      try { result = await sky.invoke('voice:transcribe', await toWav(new Blob(chunks))); } catch { result = { ok: false, code: 'provider_error' }; }
      if (mic !== job) return;
      mic = null; onChange();
      if (result.ok) onText(result.text); else onError(result.code);
    };
    recorder.start();
    onChange();
  }
  async function toWav(blob) {
    const ctx = new OfflineAudioContext(1, 1, 16000);
    const audio = await ctx.decodeAudioData(await blob.arrayBuffer());
    const src = audio.getChannelData(0), out = new DataView(new ArrayBuffer(44 + src.length * 2));
    const w = (o, s) => [...s].forEach((c, i) => out.setUint8(o + i, c.charCodeAt(0)));
    w(0, 'RIFF'); out.setUint32(4, 36 + src.length * 2, true); w(8, 'WAVEfmt '); out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
    out.setUint32(24, 16000, true); out.setUint32(28, 32000, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true); w(36, 'data'); out.setUint32(40, src.length * 2, true);
    src.forEach((v, i) => out.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true));
    return new Uint8Array(out.buffer);
  }

  /** Command box with onset pause. Enter submits, except while an input method is composing. */
  function commandBox(onNote, { bare = false } = {}) {
    const input = h('textarea', { rows: 1, dir: 'auto', testid: 'command' });
    let onset = false, source = 'text', hint = null, drawn = '';
    const status = h('div.voice-status', { testid: 'voice-status', role: 'status' });
    status.hidden = true;
    // The class widens the island's field while it holds text.
    const setHint = (next) => { hint = next; input.classList.toggle('filled', !!input.value); refresh(); };
    const send = async () => {
      const text = input.value.trim();
      if (!text) return;
      const from = source;
      input.value = ''; onset = false; source = 'text'; setHint(null);
      const r = await sky.invoke('command:submit', { text, source: from });
      if (r && r.ok === false && r.detail) onNote(r.code);
      else if (r?.code === 'recording') onNote('recording');
    };
    function toggleVoice() {
      if (!mic && !voiceReady()) { setHint(state?.provider.configured ? 'cloud_off' : 'no_provider'); return; }
      speechSynthesis.cancel();
      hint = null;
      micToggle((text) => {
        if (!text) { setHint('no_speech'); return; }
        input.value = text; source = 'voice'; input.focus(); setHint('review');
      }, setHint, refresh);
    }
    input.addEventListener('input', () => {
      cancelVoice(refresh); // typing takes over from a clip or transcript still in progress
      input.classList.toggle('filled', !!input.value);
      if (!onset && input.value) { onset = true; sky.invoke('input:onset'); }
      if (!input.value) { onset = false; source = 'text'; setHint(null); }
    });
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && cancelVoice(refresh)) { e.preventDefault(); e.stopPropagation(); }
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
    });
    const micBtn = h('button.round', { type: 'button', testid: 'mic', onclick: toggleVoice }, icon('mic'));
    const sendBtn = h('button.round.primary', { type: 'button', testid: 'send', onclick: send }, icon('send'));
    function refresh() {
      // The island shows no example text; the field keeps a spoken name for screen readers.
      input.placeholder = bare ? '' : t('command_ph');
      input.setAttribute('aria-label', t(bare ? 'command_label' : 'command_ph'));
      const phase = mic?.phase || hint;
      micBtn.disabled = mic?.phase === 'transcribing';
      micBtn.title = t(mic?.phase === 'listening' ? 'mic_stop' : 'mic');
      micBtn.setAttribute('aria-label', micBtn.title);
      micBtn.classList.toggle('live', mic?.phase === 'listening');
      sendBtn.title = t('send'); sendBtn.setAttribute('aria-label', t('send'));
      // Rebuild only on change, so the button inside is not replaced under the pointer.
      const key = `${phase || ''}:${lang()}`;
      if (key === drawn) return;
      drawn = key;
      status.hidden = !phase;
      status.dataset.phase = phase || '';
      status.replaceChildren();
      if (!phase) return;
      const known = ['starting', 'listening', 'transcribing', 'review', 'cloud_off'].includes(phase);
      status.append(h('span', known ? t(`voice.${phase}`) : msg(phase)));
      if (phase === 'cloud_off') {
        status.append(h('button.primary.small', { type: 'button', testid: 'voice-enable', onclick: () => { setHint(null); sky.invoke('settings:set', { processing: 'cloud' }); } }, t('voice.enable')));
      }
    }
    return { input, micBtn, sendBtn, status, refresh, toggleVoice, cancelVoice: () => cancelVoice(refresh) };
  }

  function apply(next) {
    state = next;
    const root = document.documentElement;
    root.lang = next.settings.lang; root.dir = next.settings.lang === 'ar' ? 'rtl' : 'ltr'; root.dataset.theme = next.settings.theme;
  }
  /** Replace children while keeping keyboard focus on the same control. */
  function swap(root, ...kids) {
    const id = root.contains(document.activeElement) ? document.activeElement.dataset.testid : null;
    root.replaceChildren(...kids.flat().filter(Boolean));
    if (id) root.querySelector(`[data-testid="${CSS.escape(id)}"]`)?.focus();
  }
  const clock = (ms) => `${String(Math.floor(ms / 60000)).padStart(2, '0')}:${String(Math.floor(ms / 1000) % 60).padStart(2, '0')}`;
  /**
   * Three separate permissions, in one place: streaming the microphone, what the model may see, and acting.
   * Nothing changes until the button is pressed, and withdrawing works at once.
   */
  function permissionCard(s, { onDone, start }) {
    const draft = { voice: s.settings.voice === 'on' || !!start, sight: s.settings.sight, act: !!s.settings.act };
    const save = async (p) => { await sky.invoke('settings:set', p); onDone(p); };
    const see = h('select', { testid: 'perm-sight', 'aria-label': t('perm_sight'), onchange: (e) => { draft.sight = e.target.value; sync(); } }, ['off', 'text', 'full'].map((v) => h('option', { value: v, selected: draft.sight === v }, t(`sight_${v}`))));
    const act = h('input', { type: 'checkbox', checked: draft.act, testid: 'perm-act', onchange: (e) => { draft.act = e.target.checked; if (draft.act && draft.sight === 'off') { draft.sight = 'text'; see.value = 'text'; } sync(); } });
    const voice = h('input', { type: 'checkbox', checked: draft.voice, testid: 'perm-voice', onchange: (e) => { draft.voice = e.target.checked; sync(); } });
    const go = h('button.primary', { type: 'button', testid: 'perm-save', onclick: () => save({ voice: draft.voice ? 'on' : 'off', sight: draft.sight, act: draft.act, ...((draft.act || draft.sight !== 'off') && { processing: 'cloud' }) }) }, t(start ? 'perm_start' : 'perm_save'));
    const sync = () => { if (start) go.disabled = !draft.voice; };
    const line = (input, title, note) => h('label.perm', input, h('span', h('b', t(title)), h('small', t(note))));
    sync();
    return h('article.card.consent', { testid: 'permissions' }, h('header', h('b', t('perm_title'))),
      line(voice, 'perm_voice', 'perm_voice_note'),
      line(act, 'perm_act', 'perm_act_note'),
      h('label.perm.see', h('span', h('b', t('perm_sight')), h('small', t('perm_sight_note'))), see),
      h('footer', h('button.ghost', { type: 'button', testid: 'perm-cancel', onclick: () => onDone(null) }, t('cancel')),
        s.settings.voice === 'on' || s.settings.act || s.settings.sight !== 'off' ? h('button.ghost', { type: 'button', testid: 'perm-revoke', onclick: () => save({ voice: 'off', sight: 'off', act: false }) }, t('perm_revoke')) : null, go));
  }
  const recordingText = (r) => (r.app === 'excel' ? 'recording_excel' : r.app !== 'desktop' ? 'recording_now' : r.starting && r.events ? 'analysing' : r.paused ? 'recording_paused' : 'recording_desktop');
  return { permissionCard, recordingText, h, t, msg, lit, ltr, icon, badge, row, value, taskCard, traceList, verificationCard, commandBox, apply, swap, urgent, clock, listening, get state() { return state; } };
})();
