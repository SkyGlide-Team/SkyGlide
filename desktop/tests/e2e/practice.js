'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

const demoMenu = async (board, name) => {
  await board.getByRole('button', { name: 'Organize' }).click();
  await board.getByRole('menuitem', { name: 'Add folder' }).click();
  await board.getByLabel('Name', { exact: true }).click();
  await board.keyboard.type(name);
  await board.getByRole('button', { name: 'Save' }).click();
};
const demoToolbar = async (board, name) => {
  await board.getByRole('button', { name: 'New folder' }).click();
  await board.getByLabel('Folder name').click();
  await board.keyboard.type(name);
  await board.getByRole('button', { name: 'Create' }).click();
};
const clicks = (t) => t.trace.filter((s) => s.action === 'click').map((s) => s.name);

module.exports = async (s) => {
  await s.launch();
  const stored = async () => (await s.window('board.html')).evaluate(() => window.board.stored().folders.map((f) => f.title));
  await s.workspace.getByTestId('page-welcome').waitFor();
  await s.shot('welcome');
  await s.workspace.getByTestId('try-practice').click();

  // Teach -> review -> save
  const menu = await s.teach('practice-board', async () => demoMenu(await s.window('board.html'), 'مثال الشرح'), { name: 'مجلد جديد' });
  assert.equal(menu.version.route, 'Organize → Add folder → Save');
  assert.equal(menu.version.params[0].example, 'مثال الشرح');
  s.check('Fresh demonstration was recorded, reviewed and saved', { route: menu.version.route, steps: menu.version.steps });

  // Restart -> reuse with an unseen name
  await s.restart();
  assert.equal((await s.state()).skills.length, 1);
  await s.invoke('practice:reset');
  await s.hold(300);
  await s.say('سوّي لي مجلد في لوحة التدريب باسم مشاريعي AI ٢٠٢٧ بنفس طريقتي');
  const plan = await s.task('approval');
  assert.equal(plan.plan.args.folder_name, 'مشاريعي AI ٢٠٢٧');
  assert.deepEqual(await stored(), ['Archive']);
  await s.shot('approval');
  await s.overlay.getByTestId('approve').click();
  const done = await s.task('verified');
  assert.deepEqual(await stored(), ['Archive', 'مشاريعي AI ٢٠٢٧']);
  assert.deepEqual(clicks(done), ['Organize', 'Add folder', 'Save']);
  assert.ok(done.verification.channels.every((c) => c.source.startsWith('practice board')));
  await s.shot('verified');
  s.check('Skill survived restart and ran with an unseen mixed-script name', done.verification);

  // Correction before Save, stale approval
  await s.invoke('practice:reset');
  await s.hold(9000);
  await s.say('سوّي مجلد في لوحة التدريب باسم دراستي');
  const old = (await s.task('approval')).plan.token;
  await s.overlay.getByTestId('approve').click();
  await s.atCommit();
  await s.say('لا، سمّه مصادري');
  const revised = await s.task('approval');
  assert.equal(revised.plan.args.folder_name, 'مصادري');
  assert.equal((await s.invoke('task:approve', old)).code, 'stale_approval');
  assert.deepEqual(await stored(), ['Archive']);
  await s.shot('corrected');
  await s.hold(300);
  await s.overlay.getByTestId('approve').click();
  const fixed = await s.task('verified');
  assert.deepEqual(await stored(), ['Archive', 'مصادري']);
  s.check('Correction before Save voided the old approval and wrote only the new name', { rejectedToken: old, verification: fixed.verification });

  // Stop before Save
  await s.invoke('practice:reset');
  await s.hold(9000);
  await s.say('سوّي مجلد في لوحة التدريب باسم لا يُحفظ');
  await s.task('approval');
  await s.overlay.getByTestId('approve').click();
  await s.atCommit();
  await s.overlay.getByTestId('stop').click();
  const stopped = await s.task('stopped');
  assert.deepEqual(await stored(), ['Archive']);
  await s.shot('stopped');
  s.check('Stop before Save left the board unchanged', { message: stopped.message, stored: await stored() });

  // Pause and resume
  await s.say('سوّي مجلد في لوحة التدريب باسم بعد الاستئناف');
  await s.task('approval');
  await s.overlay.getByTestId('approve').click();
  await s.atCommit();
  await s.overlay.getByTestId('pause').click();
  await s.task('paused');
  await s.hold(300);
  await s.overlay.getByTestId('resume').click();
  await s.task('verified');
  assert.deepEqual(await stored(), ['Archive', 'بعد الاستئناف']);
  s.check('Pause and resume produced exactly one folder', { stored: await stored() });

  // Duplicate, missing name, unknown
  await s.say('سوّي مجلد في لوحة التدريب باسم بعد الاستئناف');
  assert.equal((await s.task('clarify')).missing.slot, 'duplicate');
  await s.overlay.getByTestId('choice-keep_existing').click();
  await s.task('cancelled');
  await s.say('سوّي مجلد في لوحة التدريب');
  assert.equal((await s.task('clarify')).missing.slot, 'folder_name');
  await s.overlay.getByTestId('stop').click();
  await s.task('stopped');
  await s.say('كيف الجو اليوم؟');
  await s.overlay.getByTestId('notice').waitFor();
  assert.equal(await s.overlay.getByTestId('notice').getAttribute('data-code'), 'agent_no_provider');
  assert.deepEqual(await stored(), ['Archive', 'بعد الاستئناف']);
  s.check('Duplicate and missing name ask a question, unknown runs nothing', {});

  // Second route, same start and goal, different demonstration
  await s.invoke('practice:reset');
  const bar = await s.teach('practice-board', async () => demoToolbar(await s.window('board.html'), 'عرض ثانٍ'), { name: 'مجلد جديد', saveAs: menu.skill.id });
  assert.equal(bar.version.n, 2);
  assert.equal(bar.version.route, 'New folder → Create');
  const traces = {};
  for (const [v, want] of [[bar.version.id, ['New folder', 'Create']], [menu.version.id, ['Organize', 'Add folder', 'Save']]]) {
    await s.invoke('skills:update', { id: menu.skill.id, patch: { activeVersion: v } });
    await s.invoke('practice:reset');
    await s.say('سوّي مجلد في لوحة التدريب باسم هدف ثابت');
    await s.task('approval');
    await s.overlay.getByTestId('approve').click();
    const t = await s.task('verified');
    assert.deepEqual(clicks(t), want);
    assert.deepEqual(await stored(), ['Archive', 'هدف ثابت']);
    traces[v] = t.trace;
    await s.shot('route');
  }
  s.check('Switching the reviewed demonstration switched the executed route', traces);

  // Practice evidence must never touch, or be mistaken for, a browser outcome.
  assert.equal(fs.existsSync(path.join(s.data, 'chrome-profile')), false);
  s.check('No Chrome profile was created by practice runs', {});

  // English LTR and light theme
  for (const [lang, theme] of [['en', 'dark'], ['en', 'light'], ['ar', 'light']]) {
    await s.invoke('settings:set', { lang, theme });
    for (const p of ['home', 'library', 'history', 'settings']) {
      await s.workspace.getByTestId(`nav-${p}`).click();
      await s.workspace.getByTestId(`page-${p}`).waitFor();
      await s.shot(`${lang}-${theme}-${p}`);
    }
    assert.equal(await s.workspace.evaluate(() => document.documentElement.dir), lang === 'ar' ? 'rtl' : 'ltr');
  }
  s.check('Arabic and English, dark and light, rendered', {});
};
