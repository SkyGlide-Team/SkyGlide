'use strict';
/* global UI, sky, createLiveAudio */
(() => {
  const { h, t, msg, icon, swap, urgent } = UI;
  const $ = (id) => document.getElementById(id);
  let teaching = false, asking = null, note = null, lastKey = '', lastState = '';

  const box = UI.commandBox((code) => { note = code; render(); }, { bare: true });
  const grip = h('span.grip', { testid: 'island-grip', 'aria-hidden': 'true' });
  const round = (id, name, label, fn) => h('button.round', { type: 'button', testid: id, onclick: fn, title: t(label), 'aria-label': t(label) }, icon(name));
  const tools = h('div.tools');
  const liveStatus = h('div.voice-status.live-status', { testid: 'live-status', role: 'status' });
  liveStatus.hidden = true;
  const liveBadge = h('span');
  const liveCaption = h('small');
  const retry = h('button.primary.small', { type: 'button', testid: 'live-retry', onclick: () => talk() });
  const dismiss = h('button.ghost.small', { type: 'button', testid: 'live-dismiss', onclick: () => { liveEvent = { phase: 'idle' }; showLive(); } });
  liveStatus.append(h('i.wave', h('i'), h('i'), h('i')), h('div.live-text', liveBadge, liveCaption), retry, dismiss);
  let liveEvent = { phase: 'idle' }, cutAt = 0;
  /** What the conversation is doing now. Speaking and executing go on while it listens. */
  function activity() {
    if (liveEvent.phase !== 'listening') return liveEvent.phase;
    if (Date.now() - cutAt < 1200) return 'interrupted';
    if (live.isSpeaking()) return 'speaking';
    return ['running', 'verifying', 'understanding'].includes(UI.state?.task?.state) ? 'executing' : 'listening';
  }
  let shownLive = '';
  function showLive() {
    const now = activity(), { code, step } = liveEvent, key = [now, code, step, UI.state?.settings.lang].join();
    if (key === shownLive) return;
    shownLive = key;
    liveStatus.hidden = now === 'idle';
    liveStatus.dataset.phase = liveEvent.phase;
    liveStatus.dataset.activity = now;
    if (code) liveStatus.dataset.code = code; else delete liveStatus.dataset.code;
    liveBadge.textContent = code ? msg(code) : t(step ? `live.step_${step}` : `live.${now}`);
    retry.hidden = dismiss.hidden = now !== 'error';
    retry.textContent = t('retry'); dismiss.textContent = t('close');
    if (['idle', 'error', 'connecting'].includes(now)) liveCaption.textContent = '';
    fitWindow();
  }
  setInterval(showLive, 150);
  /** The one button: ends a conversation, or starts one, asking for permission the first time. */
  function talk() {
    box.cancelVoice();
    if (live.isActive()) { live.toggle(); return; }
    if (UI.state?.settings.voice !== 'on' && UI.state?.provider.liveAvailable) { asking = { start: true }; teaching = false; render(true); return; }
    live.toggle();
  }
  const live = createLiveAudio((event) => {
    if (event.type === 'state') {
      liveEvent = event;
      showLive();
    } else if (event.type === 'barge') {
      if (['speaking', 'executing'].includes(liveStatus.dataset.activity)) cutAt = Date.now(); // only if something was cut off
      showLive();
    } else if (event.type === 'caption' || event.type === 'transcript') {
      liveCaption.textContent = event.text;
    }
    fitWindow();
  });
  $('pill').append(h('img.plane', { src: 'brand/airplane.png', alt: 'SkyGlide', draggable: 'false' }), box.input, box.micBtn, box.sendBtn, tools, grip);
  $('chat').append(box.status, liveStatus);

  /** Short spoken status for voiced requests, only if Windows has a local Arabic voice. */
  function announce(s, now) {
    if (live.isActive() || UI.listening() || s.settings.lang !== 'ar' || s.task?.utterances?.at(-1)?.source !== 'voice') return;
    if (!['approval', 'clarify', 'verified', 'mismatch', 'blocked', 'uncertain', 'stopped'].includes(now)) return;
    const voice = speechSynthesis.getVoices().find((v) => v.localService && v.lang.toLowerCase().startsWith('ar'));
    if (!voice) return;
    const words = new SpeechSynthesisUtterance(t(`state.${now}`));
    words.voice = voice; words.lang = voice.lang;
    speechSynthesis.cancel(); speechSynthesis.speak(words);
  }
  speechSynthesis.getVoices(); // the list loads on first request
  /** Only as large as the pill when idle; full width while there is something to read. */
  function fitWindow() {
    const expanded = $('panel').childElementCount > 0 || !liveStatus.hidden || !box.status.hidden;
    document.body.classList.toggle('expanded', expanded);
    const chat = $('chat'), gap = $('stack').offsetHeight - chat.offsetTop - chat.offsetHeight;
    sky.invoke('overlay:size', { width: expanded ? 460 : $('pill').offsetWidth + 20, height: $('stack').offsetHeight + 28, panel: expanded && UI.state?.glass ? { height: chat.offsetHeight, bottom: gap + 14, side: 10 } : null });
  }

  function recordingCard(r) {
    const stop = async () => {
      const meta = await sky.invoke('teach:stop');
      teaching = false;
      if (meta?.id) await sky.invoke('window:workspace', `review/${meta.id}`); else note = meta?.code || 'error';
      render();
    };
    return h('article.card.recording',
      h('header', h('span.badge.bad', h('i.dot'), t('state.learning')), h('b', t(`app.${r.app}`)), h('time', { 'data-since': r.startedAt }, UI.clock(Date.now() - r.startedAt))),
      // Once the work has begun the card shrinks, to cover as little of the user's program as it can.
      r.app === 'desktop' && r.events && !r.paused && !r.starting ? null : h('p.message', t(UI.recordingText(r))),
      r.effect ? h('p.note.good', { testid: 'effect-seen' }, icon('check'), t('effect_seen')) : null,
      h('footer', r.app === 'excel' ? h('button.ghost', { type: 'button', onclick: () => sky.invoke('teach:open-workbook') }, t('open_copy')) : null,
        r.app === 'desktop' ? h('button.ghost', { type: 'button', testid: 'overlay-teach-pause', onclick: () => sky.invoke('teach:pause', !r.paused) }, t(r.paused ? 'resume' : 'pause')) : null,
        h('button.ghost', { type: 'button', testid: 'overlay-teach-cancel', onclick: () => sky.invoke('teach:cancel') }, t('discard')),
        urgent('button.danger', { type: 'button', testid: 'overlay-teach-stop', disabled: r.starting }, stop, icon('stop'), t('stop_rec'))));
  }
  const teachCard = (s) => h('article.card', h('header', h('b', t('choose_source'))),
    h('div.choices', s.targets.map((k) => h('button.ghost', {
      type: 'button', testid: `overlay-teach-${k.app}`,
      onclick: async () => {
        teaching = false;
        if (k.app === 'excel') { await sky.invoke('window:workspace', 'teach'); render(); return; } // needs a workbook choice
        const r = await sky.invoke('teach:start', { app: k.app });
        if (r?.ok === false) note = r.code;
        render();
      }
    }, t(k.app === 'desktop' ? 'app.desktop_any' : `app.${k.app}`), h('small', t(`appnote.${k.app}`))))));

  function render(force) {
    const s = UI.state;
    if (!s) return;
    document.body.classList.toggle('glass', !!s.glass);
    box.refresh();
    const code = note || s.task?.notice?.code;
    const key = JSON.stringify([s.task, s.recording && [s.recording.id, s.recording.starting, s.recording.effect, s.recording.paused, !!s.recording.events], s.settings, s.provider, s.live, teaching, asking, code]);
    if (key !== lastKey && asking && !force) return; // choices being made are not redrawn under the pointer
    if (key !== lastKey) {
      lastKey = key;
      swap(tools,
        Object.assign(round('live-toggle', 'wave', ['connecting', 'listening', 'reconnecting'].includes(s.live?.phase) ? 'live.stop' : 'live.start', talk), { className: `round talk${['connecting', 'listening', 'reconnecting'].includes(s.live?.phase) ? ' on' : ''}` }),
        round('overlay-permissions', 'shield', 'perm_title', () => { asking = asking ? null : { start: false }; teaching = false; render(true); }),
        round('overlay-teach', 'cap', 'teach', () => { teaching = !teaching; note = null; render(); }),
        round('overlay-workspace', 'window', 'open_workspace', () => sky.invoke('window:workspace')));
      swap($('panel'),
        asking ? UI.permissionCard(s, { start: asking.start, onDone: (p) => { const go = asking?.start && p?.voice === 'on'; asking = null; render(true); if (go) live.toggle(); } }) : s.recording ? recordingCard(s.recording) : teaching ? teachCard(s) : UI.taskCard(s, { compact: true, onModify: () => box.input.focus() }),
        code ? h('p.notice', { testid: 'notice', 'data-code': code }, msg(code)) : null);
      fitWindow();
      const now = s.recording ? 'learning' : s.task?.state;
      if (now && now !== lastState) { $('live').textContent = t(`state.${now}`); announce(s, now); }
      lastState = now;
    }
  }
  const sizes = new ResizeObserver(fitWindow);
  for (const id of ['stack', 'pill']) sizes.observe($(id));
  setInterval(() => { for (const e of document.querySelectorAll('[data-since]')) e.textContent = UI.clock(Date.now() - Number(e.dataset.since)); }, 500);
  box.input.addEventListener('input', () => { if (note) { note = null; render(); } });
  document.addEventListener('keydown', (e) => {
    // Normally the global shortcut takes this; this covers a failed registration.
    if (e.ctrlKey && e.altKey && e.code === 'Space' && !e.repeat) { e.preventDefault(); talk(); return; }
    if (e.key !== 'Escape' || box.cancelVoice()) return;
    if (asking) { asking = null; render(true); return; }
    if (live.isActive()) { live.stop(); return; }
    if (teaching) { teaching = false; render(); } else if (UI.state?.task?.state === 'approval') sky.invoke('task:cancel');
  });
  sky.on('state', (s) => { UI.apply(s); render(); });
  sky.on('focus-command', () => box.input.focus());
  sky.on('live-toggle', talk);
  sky.invoke('state:get').then((s) => { UI.apply(s); render(); });
})();
