'use strict';
/* global UI, sky */
(() => {
  const { h, t, msg, lit, ltr, icon, swap, badge, row, urgent } = UI;
  const nav = document.getElementById('nav'), main = document.getElementById('main'), live = document.getElementById('live');
  const NAV = [['home', 'home'], ['teach', 'cap'], ['library', 'book'], ['history', 'clock'], ['privacy', 'shield'], ['settings', 'sliders']];
  let page = null, update = () => {}, navKey = '', lastState = '';
  const st = () => UI.state;
  const go = (p) => { if (location.hash === `#${p}`) route(); else location.hash = p; };
  const btn = (spec, id, label, onclick, extra) => h(`button.${spec}`, { type: 'button', testid: id, onclick, ...extra }, label);
  const title = (a, b) => h('div.title', h('h1', a), b ? h('p', b) : null);

  /** Destructive actions need a second press on the same button. */
  function confirmBtn(id, label, fn) {
    let armed = false;
    return btn('ghost', id, label, (e) => {
      if (armed) { fn(); return; }
      armed = true;
      e.currentTarget.classList.add('danger');
      e.currentTarget.textContent = t('confirm_delete');
    });
  }

  function drawNav() {
    const s = st(), now = page.split('/')[0];
    const key = JSON.stringify([now, s.settings.lang, s.settings.theme, s.task?.state, !!s.recording]);
    if (key === navKey) return;
    navKey = key;
    swap(nav,
      h('div.logo', { role: 'img', 'aria-label': 'SkyGlide' }, h('img', { src: 'brand/airplane.png', alt: '' }), h('span.word')),
      btn('primary', 'nav-new', [icon('plus'), t('new_task')], () => { go('home'); main.querySelector('textarea')?.focus(); }),
      NAV.map(([p, i]) => h('button.nav', { type: 'button', testid: `nav-${p}`, 'aria-current': now === p || (p === 'teach' && now === 'review') || (p === 'library' && ['skill', 'edit'].includes(now)) ? 'page' : null, onclick: () => go(p) }, icon(i), h('span', t(p)))),
      h('div.foot', badge(s.recording ? 'learning' : s.task?.state || 'idle'), h('small', t('tagline'))));
  }

  // ---- pages: each mounts once and returns an updater ---------------------------------------
  const pages = {
    welcome(root) {
      const finish = (next) => { sky.invoke('settings:set', { onboarded: true }); go(next); };
      root.append(h('section.hero', h('img.hero-plane', { src: 'brand/airplane.png', alt: '' }), h('h1', t('welcome_title')), h('p.big', t('tagline')),
        h('ol.intro', [1, 2, 3].map((n) => h('li', t(`welcome_${n}`)))),
        h('div.actions', btn('ghost', 'try-practice', t('try_practice'), () => finish('teach')), btn('primary', 'onboard-start', t('start'), () => finish('home')))));
    },

    home(root) {
      const slot = h('div');
      let note = null, key = '';
      const draw = () => {
        const s = st(), code = note || s.task?.notice?.code;
        box.refresh();
        const k = JSON.stringify([s.task, code, s.skills.length, s.settings, s.liveBlocked]);
        if (k === key) return;
        key = k;
        swap(slot, code ? h('p.notice', { testid: 'notice', 'data-code': code }, msg(code)) : null, UI.taskCard(s, { onModify: () => box.input.focus() }),
          s.liveBlocked && !s.task?.state ? consent(s) : null,
          s.task?.state ? null : h('div.ways', way('live', 'play', 'way_live', () => box.input.focus()), way('teach', 'cap', 'way_teach', () => go('teach')), way('library', 'book', 'way_library', () => go('library'), s.skills.filter((x) => !x.archived).length)));
      };
      const way = (id, i, key, fn, n) => h(`button.way.${id}`, { type: 'button', testid: `way-${id}`, onclick: fn }, icon(i), h('b', t(key), n ? ` · ${n}` : ''), h('small', t(`${key}_note`)));
      const allow = (sight) => sky.invoke('settings:set', { processing: 'cloud', sight, act: true });
      // Seeing the screen is a separate, informed choice. Without a provider there is nothing to turn on.
      const consent = (s) => h('article.card.consent', { testid: 'consent' }, h('h2', t('consent_title')), s.liveBlocked === 'agent_no_provider' ? h('p.notice', { testid: 'no-provider' }, t('consent_no_provider'))
        : [h('ul', [1, 2, 3].map((n) => h('li', t(`consent_${n}`)))), h('footer', btn('ghost', 'allow-text', t('consent_text'), () => allow('text')), btn('primary', 'allow-full', t('consent_full'), () => allow('full')))]);
      const box = UI.commandBox((c) => { note = c; draw(); });
      box.input.addEventListener('input', () => { note = null; });
      root.append(title(t('home'), t('tagline')), h('div.command', box.input, box.micBtn, box.sendBtn), box.status, slot);
      draw();
      return draw;
    },

    teach(root) {
      let chosen = 'desktop', workbook = null, error = null, key = '';
      const slot = h('div');
      const start = async () => {
        error = null;
        const r = await sky.invoke('teach:start', { app: chosen, workbook });
        if (r?.ok === false) { error = r.code; key = ''; draw(); }
      };
      const stop = async () => { const m = await sky.invoke('teach:stop'); if (m?.id) go(`review/${m.id}`); };
      const draw = () => {
        const s = st(), r = s.recording;
        const k = JSON.stringify([r && [r.id, r.starting, r.effect, r.events, r.paused, r.lastApp], chosen, workbook, error, s.targets, s.settings.lang]);
        if (k === key) return;
        key = k;
        const books = s.targets.find((x) => x.app === 'excel').workbooks;
        workbook ||= books[0];
        swap(slot, stepper(r ? 1 : 0), r ? h('article.card.recording',
          h('header', h('span.badge.bad', h('i.dot'), t('state.learning')), h('b', t(`app.${r.app}`)), h('time', { 'data-since': r.startedAt }, '00:00')),
          h('p', t(UI.recordingText(r))),
          r.app === 'excel' ? null : row(t('events'), String(r.events), r.lastApp ? [' · ', lit(r.lastApp)] : null), r.effect ? h('p.note.good', icon('check'), t('effect_seen')) : null,
          h('footer', r.app === 'excel' ? btn('primary', 'open-copy', t('open_copy'), () => sky.invoke('teach:open-workbook')) : null, r.app === 'desktop' ? btn('ghost', 'teach-pause', t(r.paused ? 'resume' : 'pause'), () => sky.invoke('teach:pause', !r.paused), { disabled: r.starting }) : null, btn('ghost', 'teach-cancel', t('discard'), () => sky.invoke('teach:cancel')),
            urgent('button.danger', { type: 'button', testid: 'teach-stop', disabled: r.starting }, stop, icon('stop'), t('stop_rec'))))
          : h('article.card', h('h2', t('choose_source')),
            error ? h('p.notice', { testid: 'notice', 'data-code': error }, msg(error)) : null,
            h('div.sources', { role: 'radiogroup', 'aria-label': t('choose_source') }, s.targets.map((x) => h('button.source', { type: 'button', role: 'radio', 'aria-checked': String(chosen === x.app), testid: `source-${x.app}`, onclick: () => { chosen = x.app; draw(); } },
              icon(x.app === 'excel' ? 'sliders' : x.app === 'desktop' ? 'cap' : 'window'), h('b', t(x.app === 'desktop' ? 'app.desktop_any' : `app.${x.app}`)), h('small', t(`appnote.${x.app}`))))),
            chosen === 'excel' ? h('div.inline', h('label', t('param.workbook'), h('select', { testid: 'teach-workbook', onchange: (e) => { workbook = e.target.value; } }, books.map((b) => h('option', { value: b, selected: b === workbook }, b)))),
              btn('ghost', 'teach-pick', t('pick_file'), async () => { const n = await sky.invoke('excel:pick'); if (typeof n === 'string') { workbook = n; draw(); } })) : null,
            h('footer', chosen === 'practice-board' ? btn('ghost', 'practice-reset', t('reset_practice'), () => sky.invoke('practice:reset')) : null,
              btn('primary', 'teach-start', t('start_rec'), start))));
      };
      root.append(title(t('teach')), slot);
      draw();
      return draw;
    },

    /** A saved method opened again. It works from the skill itself, with its pictures if they still exist. */
    async edit(root, skillId) {
      const s = st().skills.find((x) => x.id === skillId), v = s?.versions.find((x) => x.id === s.activeVersion);
      const rec = v?.recordingId && await sky.invoke('recordings:get', v.recordingId);
      return pages.review(root, v?.recordingId, v && { app: s.app, frames: rec?.frames || [], startedAt: rec?.startedAt || 0, durationMs: rec?.durationMs || 0, candidate: { ...v, issues: [], suggestedName: s.name } }, s);
    },

    async review(root, id, given, skill) {
      const meta = given || await sky.invoke('recordings:get', id);
      if (!meta?.candidate) { root.append(title(t('review')), h('p.notice', msg('error'))); return null; }
      const c = meta.candidate, flow = c.goal === 'workflow';
      const draft = { steps: c.steps.map((s) => ({ id: s.id, name: s.target.name, required: s.required, param: s.param })), rebound: false, frame: 0, objective: c.objective || '', labels: Object.fromEntries(c.params.map((p) => [p.name, p.label || ''])), name: flow ? c.suggestedName || '' : c.goal === 'create_folder' ? (st().settings.lang === 'ar' ? 'إنشاء مجلد' : 'Create a folder') : (st().settings.lang === 'ar' ? 'تمييز المصاريف' : 'Highlight expenses'), aliases: skill ? skill.aliases.join('، ') : '', skillId: '' };
      const src = new Map(c.steps.map((s) => [s.id, s]));

      const img = h('img.frame', { alt: '' }), scrub = h('input', { type: 'range', min: 0, max: Math.max(0, meta.frames.length - 1), value: 0, 'aria-label': t('rec'), testid: 'scrub', oninput: () => show(Number(scrub.value)) }), time = h('time');
      const show = async (i) => {
        if (!meta.frames[i]) return;
        draft.frame = i; scrub.value = i;
        time.textContent = `${UI.clock(meta.frames[i].t - meta.startedAt)} / ${UI.clock(meta.durationMs)}`;
        const url = await sky.invoke('teach:frame', { id, index: i });
        if (draft.frame === i && typeof url === 'string') img.src = url;
      };
      let timer = null;
      const play = () => {
        if (timer) { clearInterval(timer); timer = null; return; }
        if (draft.frame >= meta.frames.length - 1) draft.frame = -1;
        timer = setInterval(() => { if (!img.isConnected || draft.frame >= meta.frames.length - 1) { clearInterval(timer); timer = null; } else show(draft.frame + 1); }, 500);
      };

      /** Marks a step's text as data for one run, or as a fixed part of the method. */
      const vary = (d, on) => {
        if (!on) { d.param = undefined; return; }
        const s = src.get(d.id), text = s.example ?? s.target.name;
        const twin = draft.steps.find((o) => o.param && (src.get(o.id).example ?? src.get(o.id).target.name) === text);
        let n = 1; while (draft.steps.some((o) => o.param === `value${n}`)) n++;
        d.param = twin ? twin.param : `value${n}`;
        if (!twin) draft.labels[d.param] = '';
      };
      const flowValue = (d, s) => (s.action === 'fill' || s.action === 'click' ? h('div.step-value', s.action === 'fill' ? lit(s.example) : null,
        h('label.check', h('input', { type: 'checkbox', checked: !!d.param, testid: `vary-${d.id}`, onchange: (e) => { vary(d, e.target.checked); drawSteps(); } }), t('changes')),
        d.param ? h('input', { value: draft.labels[d.param] || '', dir: 'auto', placeholder: t('value_label'), 'aria-label': t('value_label'), testid: `label-${d.id}`, oninput: (e) => { draft.labels[d.param] = e.target.value; } }) : null) : null);
      const verb = (s) => t(!flow ? `action.${s.action}` : s.action === 'press' ? 'action.key' : s.count === 2 ? 'action.dblclick' : `action.${s.action}`);
      const stepsBox = h('ol.steps', { testid: 'review-steps' });
      const drawSteps = () => swap(stepsBox, draft.steps.map((d, i) => {
        const s = src.get(d.id), last = i === draft.steps.length - 1;
        const move = (by) => { const [x] = draft.steps.splice(i, 1); draft.steps.splice(i + by, 0, x); drawSteps(); };
        return h('li', { 'data-name': d.name },
          h('div.step-main', h('b', verb(s)), flow && s.action === 'press' ? h('kbd', ltr(s.key)) : null, flow && s.action !== 'click' ? h('span', lit(d.name || (s.action === 'press' ? '' : s.target.role))) :
            h('input', { value: d.name, dir: 'auto', 'aria-label': t(`action.${s.action}`), testid: `step-${d.id}`, oninput: (e) => { d.name = e.target.value; } }),
            h(`span.tag${d.name !== s.target.name ? '.warn' : ''}`, d.name !== s.target.name ? t('edited_tag') : t('observed_tag')), s.commit ? h('span.tag.brand', t('commit_step')) : null),
          flow ? flowValue(d, s) : null, s.note ? h('p.step-note', lit(s.note)) : null,
          h('div.step-side',
            !flow && s.action === 'fill' ? (d.param ? h('small', t('param.folder_name'), ' · ', lit(s.example)) : btn('ghost.small', `bind-${d.id}`, t('is_name'), () => { for (const o of draft.steps) o.param = undefined; d.param = 'folder_name'; draft.rebound = true; drawSteps(); drawIssues(); })) : null,
            s.commit ? null : h('label.check', h('input', { type: 'checkbox', checked: d.required, onchange: (e) => { d.required = e.target.checked; } }), t('required')),
            btn('ghost.small', `evidence-${d.id}`, UI.clock(Math.max(0, s.evidence.t - meta.startedAt)), () => show(s.evidence.frame), { title: t('rec') }),
            btn('ghost.small', `up-${d.id}`, '↑', () => move(-1), { disabled: i === 0, 'aria-label': t('up') }), btn('ghost.small', `down-${d.id}`, '↓', () => move(1), { disabled: last, 'aria-label': t('down') }),
            btn('ghost.small', `del-${d.id}`, '×', () => { draft.steps.splice(i, 1); drawSteps(); }, { disabled: s.commit, 'aria-label': t('remove') })));
      }));

      const issues = h('div'), error = h('div');
      const open = () => c.issues.filter((i) => !(i === 'name_not_matched' && draft.rebound));
      const saveBtn = btn('primary', 'skill-save', t('save_skill'), async () => {
        const r = await sky.invoke('skills:save', { ...(skill ? { fromSkill: skill.id } : { recordingId: id }), objective: draft.objective, labels: draft.labels, name: draft.name, aliases: draft.aliases.split(/[,،]/), skillId: draft.skillId, steps: c.steps.length ? draft.steps : undefined, editedIssues: draft.rebound });
        if (r?.skillId) {
          UI.apply(await sky.invoke('state:get'));
          go(`skill/${r.skillId}`);
        } else {
          swap(error, h('p.notice', { testid: 'save-error' }, msg('error'), h('small', ltr(r?.detail || ''))));
        }
      });
      const drawIssues = () => { swap(issues, open().map((i) => h('p.notice', { testid: 'issue', 'data-code': i }, t(`issue.${i}`)))); saveBtn.disabled = open().length > 0; };

      const same = st().skills.filter((s) => s.goal === c.goal && s.app === c.app);
      root.append(title(t(skill ? 'edit_title' : 'review_title'), t(flow ? 'app.desktop_any' : `app.${meta.app}`)), skill ? '' : stepper(2), issues, ...(c.notes || []).map((n) => h('p.notice', { testid: 'note', 'data-code': n }, t(`note.${n}`))), h('div.cols',
        h('article.card', meta.frames.length ? [img, h('div.inline', btn('ghost', 'play', [icon('play'), t('play')], play), scrub, time)] : h('p.note', t('no_frames'))),
        h('article.card', c.steps.length ? [h('h2', t('editable_steps')), stepsBox] : null,
          flow ? null : h('h2', t('params')), flow ? null : c.params.map((p) => row(t(`param.${p.name}`), p.example === null ? '—' : [h('small', `${t('example')}: `), UI.value(p.name, p.example)])),
          c.scope ? row(t('target'), ltr(c.scope.parentTitle)) : null,
          flow ? h('label.field', t('objective'), h('textarea', { value: draft.objective, dir: 'auto', rows: 2, testid: 'skill-objective', oninput: (e) => { draft.objective = e.target.value; } })) : null,
          h('label.field', t('skill_name'), h('input', { value: draft.name, dir: 'auto', testid: 'skill-name', oninput: (e) => { draft.name = e.target.value; } })),
          h('label.field', t('aliases'), h('input', { value: draft.aliases, dir: 'auto', testid: 'skill-aliases', oninput: (e) => { draft.aliases = e.target.value; } })),
          same.length && !skill ? h('label.field', t('save_as'), h('select', { testid: 'save-as', onchange: (e) => { draft.skillId = e.target.value; } }, h('option', { value: '' }, t('new_skill')), same.map((s) => h('option', { value: s.id }, `${t('new_version_of')} ${s.name}`)))) : null,
          error, h('footer', skill ? btn('ghost', 'edit-cancel', t('cancel'), () => go(`skill/${skill.id}`)) : btn('ghost', 'retake', t('retake'), async () => { await sky.invoke('recordings:delete', id); go('teach'); }), saveBtn))));
      drawSteps(); drawIssues(); show(0);
      return null;
    },

    library(root) {
      let q = '', archived = false, key = '';
      const slot = h('div.grid', { testid: 'skills' });
      const draw = () => {
        const s = st(), k = JSON.stringify([s.skills, q, archived, s.settings.lang]);
        if (k === key) return;
        key = k;
        const list = s.skills.filter((x) => (archived || !x.archived) && [x.name, ...x.aliases, t(`app.${x.app}`)].join(' ').toLowerCase().includes(q.toLowerCase()));
        swap(slot, list.length ? list.map((x) => {
          const v = x.versions.find((y) => y.id === x.activeVersion);
          return h('article.card.skill', { testid: `skill-${x.id}`, 'data-app': x.app }, h('header', h('b', lit(x.name)), x.preferred ? h('span.tag.brand', t('preferred')) : null), h('p', t(`app.${x.app}`)), v.route ? h('small', ltr(v.route)) : null,
            h('p', h('span.tag', `${t('version')} ${v.n}`), h(`span.tag${v.verifiedRuns ? '.good' : ''}`, v.verifiedRuns ? `${t('state.verified')} · ${v.verifiedRuns}` : t('reviewed'))),
            h('footer', btn('ghost', `details-${x.id}`, t('details'), () => go(`skill/${x.id}`)), x.archived ? null : btn('primary', `use-${x.id}`, t('use'), () => { go('home'); setTimeout(() => { const box = main.querySelector('textarea'); if (box && x.goal === 'workflow') { box.value = x.name; box.dispatchEvent(new Event('input')); } box?.focus(); }, 80); })));
        }) : h('article.card.empty', h('h2', t('empty_skills')), btn('primary', 'empty-teach', t('teach'), () => go('teach'))));
      };
      root.append(title(t('library')), h('div.inline', h('input', { type: 'search', placeholder: t('search'), 'aria-label': t('search'), testid: 'search', oninput: (e) => { q = e.target.value; draw(); } }),
        h('label.check', h('input', { type: 'checkbox', onchange: (e) => { archived = e.target.checked; draw(); } }), t('show_archived'))), slot);
      draw();
      return draw;
    },

    skill(root, id) {
      let key = '';
      const slot = h('div');
      const patch = (p) => sky.invoke('skills:update', { id, patch: p });
      const draw = () => {
        const x = st().skills.find((k) => k.id === id), k = JSON.stringify([x, st().settings.lang]);
        if (k === key) return;
        key = k;
        if (!x) { go('library'); return; }
        const name = h('input', { value: x.name, dir: 'auto', testid: 'edit-name' }), aliases = h('input', { value: x.aliases.join('، '), dir: 'auto' });
        swap(slot, title(lit(x.name), t(`app.${x.app}`)), h('div.cols',
          h('article.card', h('label.field', t('skill_name'), name), h('label.field', t('aliases'), aliases),
            h('footer', x.goal === 'workflow' ? btn('ghost', 'edit-method', t('edit_method'), () => go(`edit/${id}`)) : btn('ghost', 'prefer', x.preferred ? t('preferred') : t('prefer'), () => patch({ preferred: true }), { disabled: x.preferred }),
              btn('ghost', 'archive', t(x.archived ? 'unarchive' : 'archive'), () => patch({ archived: !x.archived })), confirmBtn('delete-skill', t('delete'), async () => { await sky.invoke('skills:remove', id); go('library'); }),
              btn('primary', 'save-meta', t('save'), () => patch({ name: name.value, aliases: aliases.value.split(/[,،]/) })))),
          h('div', [...x.versions].reverse().map((v) => h('article.card', { testid: `version-${v.n}` },
            h('header', h('b', `${t('version')} ${v.n}`), v.id === x.activeVersion ? h('span.tag.good', t('active')) : null, !v.intact ? h('span.tag.bad', t('invalid_version')) : null, h('span.tag', `${t('verified_n')}: ${v.verifiedRuns}`)),
            v.objective ? h('p', lit(v.objective)) : null,
            v.steps.length ? h('ol.trace', v.steps.map((s) => h('li', x.goal === 'workflow' ? [t(s.action === 'press' ? 'action.key' : `action.${s.action}`), ' ', s.key ? [ltr(s.key), ' · '] : null, lit(s.target.name || s.target.role), s.param ? [' ← ', h('span.tag.brand', lit(v.params.find((p) => p.name === s.param)?.label || t('changes')))] : s.example !== undefined ? [' ← ', lit(s.example)] : null]
              : [t(`action.${s.action}`), ' ', ltr(s.target.name), s.param ? [' ← ', t(`param.${s.param}`)] : null]))) : row(t('method'), ltr('Greater Than')),
            v.scope ? row(t('target'), ltr(v.scope.parentTitle)) : null, v.id !== x.activeVersion && v.intact ? h('footer', btn('ghost', `activate-${v.n}`, t('use_version'), () => patch({ activeVersion: v.id }))) : null)))));
      };
      root.append(slot);
      draw();
      return draw;
    },

    async history(root) {
      const slot = h('div', { testid: 'runs' });
      let key = '';
      const draw = async () => {
        const s = st(), k = JSON.stringify([s.task?.id, s.task?.state, s.settings.lang]);
        if (k === key) return;
        key = k;
        const list = await sky.invoke('runs:list');
        swap(slot, list.length ? list.map((r) => h('details.card', { testid: `run-${r.id}`, 'data-state': r.state }, h('summary', badge(r.state), lit(r.utterances[0].text), h('time', new Date(r.createdAt).toLocaleString(s.settings.lang === 'ar' ? 'ar' : 'en'))),
          r.message ? h('p', msg(r.message.code)) : null, r.skillName ? row(t('method'), lit(r.skillName), ` · ${t('version')} ${r.versionN}`) : null,
          r.trace.length ? UI.traceList(r) : null, r.verification ? UI.verificationCard(r.verification) : null,
          h('footer', r.state === 'uncertain' ? btn('primary', `reconcile-${r.id}`, t('reconcile'), () => sky.invoke('task:reconcile', r.id)) : null, r.verification?.output ? btn('ghost', `out-${r.id}`, t('open_file'), () => sky.invoke('excel:output', r.id)) : null)))
          : h('article.card.empty', h('h2', t('empty_runs'))));
      };
      root.append(title(t('history')), slot);
      await draw();
      return draw;
    },

    async privacy(root) {
      const slot = h('div');
      const draw = async () => {
        const list = await sky.invoke('recordings:list');
        swap(slot, list.map((r) => h('div.card.line', h('span', t(`app.${r.app}`), ' · ', new Date(r.startedAt).toLocaleString(st().settings.lang), ` · ${r.frames} ${t('frames')}`),
          confirmBtn(`delete-${r.id}`, t('delete'), async () => { await sky.invoke('recordings:delete', r.id); draw(); }))));
      };
      root.append(title(t('privacy')), h('article.card', h('p', t('privacy_scope')), h('p', t('privacy_local')), h('p', t('privacy_cloud')), row(t('processing'), t(st().provider.enabled ? 'cloud' : 'local'))), h('h2', t('recordings')), slot);
      await draw();
      return null;
    },

    settings(root) {
      let key = '';
      const slot = h('div');
      const pick = (label, name, options) => h('div.setting', h('span', t(label)), h('div.segment', { role: 'radiogroup', 'aria-label': t(label) }, options.map(([v, l, off]) => h('button', { type: 'button', role: 'radio', testid: `${name}-${v}`, disabled: off, 'aria-checked': String(st().settings[name] === v), onclick: () => sky.invoke('settings:set', { [name]: v }) }, l))));
      const draw = () => {
        const s = st(), k = JSON.stringify([s.settings, s.provider]);
        if (k === key) return;
        key = k;
        swap(slot, title(t('settings')), h('article.card',
          pick('language', 'lang', [['ar', 'العربية'], ['en', 'English']]), pick('theme', 'theme', [['dark', t('dark')], ['light', t('light')]]),
          pick('processing', 'processing', [['local', t('local')], ['cloud', t('cloud'), !s.provider.configured]]),
          pick('sight', 'sight', [['off', t('sight_off')], ['text', t('sight_text')], ['full', t('sight_full')]]),
          pick('voice', 'perm_voice', [['off', t('no')], ['on', t('yes'), !s.provider.liveAvailable]]),
          h('label.check', h('input', { type: 'checkbox', checked: s.settings.act, testid: 'set-act', onchange: (e) => sky.invoke('settings:set', { act: e.target.checked }) }), t('perm_act')), row(t('provider'), s.provider.configured ? ltr(`${s.provider.configured} · ${s.provider.agentModel}`) : t('no_provider')),
          pick('excel_engine', 'excelEngine', [['exceljs', t('engine_file')], ['excel', t('engine_native')]]),
          h('label.setting', t('hold'), h('input', { type: 'number', min: 0, max: 10000, step: 250, value: s.settings.holdMs, onchange: (e) => sky.invoke('settings:set', { holdMs: Number(e.target.value) }) }))));
      };
      root.append(slot);
      draw();
      return draw;
    }
  };
  const stepper = (at) => h('ol.stepper', ['src', 'rec', 'review', 'saved'].map((k, i) => h('li', { 'aria-current': i === at ? 'step' : null, class: i < at ? 'done' : '' }, t(k))));

  let seq = 0;
  async function route() {
    const mine = ++seq;
    page = location.hash.slice(1) || 'home';
    const [name, arg] = page.split('/');
    const root = h('div.page', { testid: `page-${name}` });
    update = () => {};
    main.replaceChildren(root);
    document.body.classList.toggle('welcome', name === 'welcome');
    drawNav();
    const u = await (pages[name] || pages.home)(root, arg);
    if (mine === seq) update = u || (() => {});
  }
  function onState(s) {
    const before = UI.state?.settings.lang;
    UI.apply(s);
    if (page === null) return;
    drawNav();
    if (before && before !== s.settings.lang && !/^(?:review|edit)/.test(page)) { route(); return; }
    update();
    const now = s.recording ? 'learning' : s.task?.state;
    if (now && now !== lastState) live.textContent = t(`state.${now}`);
    lastState = now;
  }
  setInterval(() => { for (const e of document.querySelectorAll('[data-since]')) e.textContent = UI.clock(Date.now() - Number(e.dataset.since)); }, 500);
  addEventListener('hashchange', route);
  sky.on('state', onState);
  sky.on('navigate', go);
  sky.invoke('state:get').then((s) => { UI.apply(s); route(); });
})();
