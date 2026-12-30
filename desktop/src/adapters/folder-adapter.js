'use strict';
const { sleep } = require('./surface');

const fail = (code, detail) => Object.assign(new Error(detail || code), { code });

/** Shared behaviour for targets where a method creates a named folder through a page UI. */
class FolderAdapter {
  goal = 'create_folder';
  // Subclasses: app, isOpen(), open(), surface(), observe(), observeIndependent(), gotoScope(parentId)

  parentOf(obs, scope) {
    return obs.parents.find((p) => p.key === scope.parentKey);
  }

  async preflight(version, args) {
    if (!this.isOpen()) await this.open();
    const obs = await this.observe();
    const parent = this.parentOf(obs, version.scope);
    if (!parent) throw fail('wrong_parent');
    const same = obs.folders.filter((f) => f.parentId === parent.id && f.title === args.folder_name);
    return { baseline: obs, target: { parentId: parent.id, parentTitle: parent.title }, duplicates: same.length };
  }

  /** Reload the page at the approved parent, dropping any dialog left by an interrupted attempt. */
  async prepare(target) {
    if (!this.isOpen()) throw fail('target_closed');
    await this.gotoScope(target.parentId);
  }

  async runStep(step, args, guard) {
    if (!this.isOpen()) throw fail('target_closed');
    const s = this.surface();
    const opts = { guard, timeout: step.required ? 6000 : 1200 };
    if (step.action === 'fill') { await s.fill(step.target, args[step.param], opts); return { target: step.target.name, value: args[step.param] }; }
    const at = await s.locate(step.target, opts);
    return {
      target: at.name, matchedBy: at.by, x: Math.round(at.x), y: Math.round(at.y),
      dispatch: async () => {
        if (step.action === 'press') { await s.sg('focusAll', step.target); await s.enter(); } else await s.clickAt(at);
      }
    };
  }

  /** Last look at the real target before the only write. */
  async precommit({ version, args, target, baseline }) {
    const obs = await this.observe();
    const parent = this.parentOf(obs, version.scope);
    if (!parent || parent.id !== target.parentId) throw fail('wrong_parent');
    const selected = await this.surface().sg('selectedTree');
    if (selected.length && !selected.includes(target.parentTitle)) throw fail('wrong_parent', `selected: ${selected.join(', ')}`);
    const field = version.steps.find((s) => s.param === 'folder_name');
    const live = await this.surface().sg('resolve', field.target);
    if (live.count !== 1 || live.value !== args.folder_name) throw fail('value_mismatch');
    const known = new Set(baseline.folders.map((f) => f.id));
    if (obs.folders.some((f) => !known.has(f.id))) throw fail('target_changed');
  }

  async verify({ baseline, args, target, superseded = [] }) {
    const known = new Set(baseline.folders.map((f) => f.id));
    const judge = (obs) => {
      const fresh = obs.folders.filter((f) => !known.has(f.id));
      const ok = fresh.length === 1 && fresh[0].title === args.folder_name && fresh[0].parentId === target.parentId;
      return { source: obs.source, ok, newFolders: fresh.map(({ id, title, parentId, parentTitle }) => ({ id, title, parentId, parentTitle })) };
    };
    const channels = [];
    const until = async (read, ms) => {
      const end = Date.now() + ms;
      let last = null, error = null;
      do {
        try { last = judge(await read()); error = null; if (last.ok) return last; } catch (e) { error = e; }
        await sleep(250);
      } while (Date.now() < end);
      return last || { source: 'unavailable', ok: false, error: String(error && error.message) };
    };
    if (this.isOpen()) channels.push(await until(() => this.observe(), 4000));
    const independent = await until(() => this.observeIndependent(), this.independentWait || 4000);
    channels.push({ ...independent, independent: true });

    const seen = channels.find((c) => c.newFolders && c.newFolders.length) || channels.find((c) => c.newFolders);
    const observed = seen ? seen.newFolders : null;
    let status;
    if (independent.ok && channels.every((c) => c.ok)) status = 'verified';
    else if (!observed) status = 'uncertain';
    else if (observed.length === 0) status = 'no_effect';
    else if (channels.some((c) => c.ok)) status = 'uncertain'; // sources disagree
    else status = 'mismatch';
    return {
      status, app: this.app, checkedAt: new Date().toISOString(),
      expected: { title: args.folder_name, parentId: target.parentId, parentTitle: target.parentTitle, newFolders: 1 },
      observed: { newFolders: observed, superseded: Object.fromEntries(superseded.map((n) => [n, (observed || []).filter((f) => f.title === n).length])) },
      channels
    };
  }
}

module.exports = { FolderAdapter, fail };
