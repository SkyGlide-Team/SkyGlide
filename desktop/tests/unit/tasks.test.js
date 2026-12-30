'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { SkillStore, RunStore } = require('../../src/core/store');
const { TaskManager } = require('../../src/core/tasks');
const { learnFolderMethod } = require('../../src/core/learner');
const { FolderAdapter, fail } = require('../../src/adapters/folder-adapter');

const BAR = { id: 'bar', key: 'bookmark_bar', title: 'Bookmarks bar' };
const folder = (id, title) => ({ id, title, parentId: 'bar', parentTitle: BAR.title, parentKey: BAR.key });
const target = (role, name) => ({ role, name, id: null, tag: 'x', hosts: [], container: null });

function demo(route, title = 'مثال') {
  const names = route === 'menu' ? ['Organize', 'Add folder'] : ['New folder'];
  const events = [...names.map((n, i) => ({ t: 10 + i, action: 'click', target: target('button', n) })),
    { t: 20, action: 'fill', target: target('textbox', 'Name'), value: title }, { t: 30, action: 'click', target: target('button', route === 'menu' ? 'Save' : 'Create') }];
  return learnFolderMethod({ app: 'practice-board', events, before: { folders: [] }, after: { folders: [folder('d', title)] }, effectAt: 40 });
}

/** In-memory target. Real FolderAdapter preflight/precommit/verify, fake page. */
class Fake extends FolderAdapter {
  app = 'practice-board'; independentWait = 10;
  constructor() { super(); this.folders = []; this.open_ = true; this.typed = null; this.clicks = []; this.writes = 0; this.stepDelay = 0; }
  isOpen() { return this.open_; }
  async open() { this.open_ = true; }
  async gotoScope() { this.typed = null; }
  async observe() { return { source: 'fake', parents: [BAR], folders: this.folders.map((f) => ({ ...f })) }; }
  async observeIndependent() { return this.observe(); }
  surface() {
    const self = this;
    return {
      sg: async (m) => (m === 'selectedTree' ? [BAR.title] : m === 'resolve' ? { count: 1, value: self.typed } : true),
      fill: async (_t, v, o) => { await new Promise((r) => setTimeout(r, self.stepDelay)); o.guard(); self.typed = v; },
      locate: async (t, o) => { await new Promise((r) => setTimeout(r, self.stepDelay)); o.guard(); if (self.missing === t.name) throw fail('target_not_found'); return { name: t.name, by: 'name', x: 1, y: 1 }; },
      clickAt: async () => {
        const name = self.clicking;
        self.clicks.push(name);
        if (name === 'Save' || name === 'Create') { self.writes++; if (!self.swallow) self.folders.push(folder(`n${self.writes}`, self.wrongName || self.typed)); if (self.hang) throw fail('target_timeout'); }
      }
    };
  }
  async runStep(step, args, guard) {
    const r = await super.runStep(step, args, guard);
    const d = r.dispatch;
    return d ? { ...r, dispatch: () => { this.clicking = step.target.name; return d(); } } : r;
  }
}

function setup(hold = 0) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-'));
  const skills = new SkillStore(dir), runs = new RunStore(dir), fake = new Fake();
  const settings = { holdMs: hold };
  const tm = new TaskManager({ skills, runs, adapters: { 'practice-board': fake }, settings: () => settings });
  const teach = (route, extra) => skills.saveReviewed({ name: 'مجلد', candidate: demo(route), ...extra });
  return { dir, skills, runs, fake, tm, teach };
}
const until = async (fn) => { const end = Date.now() + 10000; while (Date.now() < end) { if (fn()) return; await new Promise((r) => setTimeout(r, 5)); } throw new Error('timed out'); };
const ASK = 'سوي مجلد باسم دراستي';

test('learns the name slot, commit step and scope from the recorded events', () => {
  const c = demo('menu');
  assert.deepEqual(c.issues, []);
  assert.equal(c.route, 'Organize → Add folder → Save');
  assert.equal(c.steps.find((s) => s.param).param, 'folder_name');
  assert.deepEqual(c.steps.map((s) => s.commit), [false, false, false, true]);
  assert.equal(c.scope.parentKey, 'bookmark_bar');
});

test('a demonstration without an effect cannot be saved', () => {
  const { skills } = setup();
  const c = learnFolderMethod({ app: 'practice-board', events: [], before: { folders: [] }, after: { folders: [] } });
  assert.ok(c.issues.includes('no_effect'));
  assert.throws(() => skills.saveReviewed({ name: 'x', candidate: c }));
});

test('approved plan creates one folder and is verified', async () => {
  const { tm, fake, teach, skills } = setup();
  const { skill, version } = teach('menu');
  await tm.handleText(ASK);
  assert.equal(tm.task.state, 'approval');
  assert.equal(fake.writes, 0);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'verified');
  assert.deepEqual(fake.folders.map((f) => f.title), ['دراستي']);
  assert.equal(skills.get(skill.id).verified[version.id].length, 1);
});

test('switching the demonstration switches the executed route from the same state', async () => {
  const { tm, fake, teach, skills } = setup();
  const a = teach('menu').skill;
  teach('toolbar', { skillId: a.id });
  for (const [n, route] of [[2, ['New folder', 'Create']], [1, ['Organize', 'Add folder', 'Save']]]) {
    skills.update(a.id, { activeVersion: skills.get(a.id).versions[n - 1].id });
    fake.folders = []; fake.clicks = [];
    await tm.handleText(ASK);
    tm.approve(tm.task.plan.token);
    await until(() => tm.task.state === 'verified');
    assert.deepEqual(fake.clicks, route);
  }
});

test('a correction before Save voids the approval and only the new name is written', async () => {
  const { tm, fake, teach } = setup(5000);
  teach('menu');
  await tm.handleText(ASK);
  const old = tm.task.plan.token;
  tm.approve(old);
  await until(() => tm.task.trace.some((s) => s.commit));
  await tm.handleText('لا، سمّه مصادري');
  assert.equal(tm.task.state, 'approval');
  assert.equal(fake.writes, 0);
  assert.equal(tm.approve(old).code, 'stale_approval');
  tm.settings = () => ({ holdMs: 0 });
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'verified');
  assert.deepEqual(fake.folders.map((f) => f.title), ['مصادري']);
  assert.equal(tm.task.verification.observed.superseded['دراستي'], 0);
});

test('Stop before Save writes nothing', async () => {
  const { tm, fake, teach } = setup(5000);
  teach('menu');
  await tm.handleText(ASK);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.trace.some((s) => s.commit));
  await tm.stop();
  assert.equal(tm.task.state, 'stopped');
  assert.equal(tm.task.stopCheck.newFolders, 0);
  assert.equal(fake.writes, 0);
});

test('pause then resume completes with exactly one write', async () => {
  const { tm, fake, teach } = setup(300);
  teach('menu');
  await tm.handleText(ASK);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.trace.some((s) => s.commit));
  tm.pause();
  assert.equal(tm.task.state, 'paused');
  await new Promise((r) => setTimeout(r, 400));
  assert.equal(fake.writes, 0);
  tm.resume();
  await until(() => tm.task.state === 'verified');
  assert.equal(fake.writes, 1);
});

test('a timeout after a possible write is checked, never repeated', async () => {
  const { tm, fake, teach } = setup();
  teach('menu');
  fake.hang = true;
  await tm.handleText(ASK);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'verified');
  assert.equal(fake.writes, 1);
});

test('mismatch keeps the actual label and no effect is reported as retry-safe', async () => {
  const { tm, fake, teach } = setup();
  teach('menu');
  fake.wrongName = 'اسم آخر';
  await tm.handleText(ASK);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'mismatch');
  assert.equal(tm.task.verification.observed.newFolders[0].title, 'اسم آخر');
  fake.folders = []; fake.wrongName = null; fake.swallow = true;
  await tm.handleText(ASK);
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'mismatch');
  assert.equal(tm.task.message.code, 'no_effect');
  assert.equal(tm.task.retrySafe, true);
});

test('duplicate asks, missing name asks, missing control blocks without a write', async () => {
  const { tm, fake, teach } = setup();
  teach('menu');
  fake.folders = [folder('old', 'دراستي')];
  await tm.handleText(ASK);
  assert.equal(tm.task.missing.slot, 'duplicate');
  await tm.choose('duplicate', 'another_name');
  await tm.handleText('مراجع Q1');
  assert.equal(tm.task.plan.args.folder_name, 'مراجع Q1');
  await tm.handleText('سوي مجلد');
  assert.equal(tm.task.missing.slot, 'folder_name');
  await tm.handleText('سوي مجلد باسم ثالث');
  fake.missing = 'Add folder';
  tm.approve(tm.task.plan.token);
  await until(() => tm.task.state === 'blocked');
  assert.equal(tm.task.message.code, 'target_not_found');
  assert.equal(fake.writes, 0);
});

test('each utterance keeps whether it was spoken or typed', async () => {
  const { tm, teach } = setup();
  teach('menu');
  await tm.handleText('أنشئ مجلد في لوحة التدريب باسم مصادر الصوت.', 'voice');
  assert.equal(tm.task.plan.args.folder_name, 'مصادر الصوت');
  await tm.handleText('لا، سمّه مصادري');
  assert.deepEqual(tm.task.utterances.map((u) => u.source), ['voice', 'text']);
});

test('unknown request leaves no plan', async () => {
  const { tm, teach } = setup();
  teach('menu');
  await tm.handleText('كيف الجو اليوم؟');
  assert.equal(tm.task, null);
  assert.equal(tm.notice.code, 'unknown_request');
});

test('skills survive reload, versions are tamper-evident, cut-off runs are not resumed', async () => {
  const { dir, runs, teach } = setup();
  const { skill } = teach('menu');
  const again = new SkillStore(dir);
  assert.ok(again.activeVersion(again.get(skill.id)));
  again.get(skill.id).versions[0].steps[0].target.name = 'Delete everything';
  assert.equal(again.activeVersion(again.get(skill.id)), null);
  runs.put({ id: 'run_a', state: 'running', createdAt: '1' });
  runs.put({ id: 'run_b', state: 'running', commitIntentAt: 'x', createdAt: '2' });
  runs.recover();
  assert.equal(runs.get('run_a').state, 'stopped');
  assert.equal(runs.get('run_b').state, 'uncertain');
});
test('the act that saved is kept when the page clock runs a few milliseconds ahead of the app', () => {
  const target = (role, name) => ({ role, name, id: '', hosts: [] });
  const events = [{ t: 10, action: 'click', target: target('button', 'New folder') }, { t: 20, action: 'fill', target: target('textbox', 'Name'), value: 'x' }, { t: 44, action: 'click', target: target('button', 'Create') }, { t: 900, action: 'click', target: target('button', 'Later') }];
  const c = learnFolderMethod({ app: 'practice-board', events, before: { folders: [] }, after: { folders: [{ id: 'd', title: 'x', parentKey: 'bookmark_bar', parentTitle: 'Bar' }] }, effectAt: 40 });
  assert.deepEqual(c.steps.map((s) => [s.target.name, s.commit]), [['New folder', false], ['Name', false], ['Create', true]]);
});
