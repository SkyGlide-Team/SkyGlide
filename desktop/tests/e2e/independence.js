'use strict';
// Direct commands must never depend on, create or change a learned skill. Saving stays an explicit
// Teach -> review -> Save action. Uses a clean temporary profile.
const assert = require('node:assert/strict');

module.exports = async (s) => {
  await s.launch();
  const skills = async () => (await s.state()).skills;
  const snapshot = async () => JSON.stringify((await skills()).map((k) => [k.id, k.name, k.activeVersion, k.versions.length]));
  assert.deepEqual(await skills(), [], 'the clean profile already has a skill');

  const direct = async () => {
    const before = (await s.state()).task?.id;
    await s.say('افتحي الرسام وارسمي قلب');
    const t = await s.task(['verified', 'completed', 'blocked'], 60000);
    assert.notEqual(t.id, before);
    assert.equal(t.directPlan?.kind, 'paint_heart');
    assert.notEqual(t.state, 'blocked', t.verification?.detail);
    assert.equal((await s.state()).recording, null, 'a direct command started a recording');
    return t;
  };

  const first = await direct();
  assert.deepEqual(await skills(), [], 'a direct command created a skill');
  s.check('A direct command ran with an empty library and saved nothing', { state: first.state, detail: first.verification.detail });

  // Explicit teaching: nothing is stored until Save is pressed (Session.teach presses it after review).
  await s.workspace.getByTestId('try-practice').click(); // leaves the first-run welcome page
  await s.invoke('practice:reset');
  const taught = await s.teach('practice-board', async () => {
    assert.deepEqual(await skills(), [], 'recording alone created a skill');
    const board = await s.window('board.html');
    await board.getByRole('button', { name: 'New folder' }).click();
    await board.getByLabel('Folder name').click();
    await board.keyboard.type('مثال');
    await board.getByRole('button', { name: 'Create' }).click();
  }, { name: 'مجلد جديد' });
  assert.equal((await skills()).length, 1);
  s.check('Teach, review and a separate Save created exactly one skill', { route: taught.version.route });

  const saved = await snapshot();
  await direct();
  assert.equal(await snapshot(), saved, 'a direct command changed the library');
  s.check('A later direct command left the saved skill untouched', {});
};
