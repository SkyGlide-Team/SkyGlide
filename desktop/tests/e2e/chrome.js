'use strict';
// Real installed Chrome. The "user" is a second CDP client with its own element finder, and
// outcomes are read by this file straight from the profile's Bookmarks file.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
const { until, sleep, freePort } = require('./harness');

const DEEP = `(() => { const out = []; (function walk(r) { for (const e of r.querySelectorAll('*')) { out.push(e); if (e.shadowRoot) walk(e.shadowRoot); } })(document);
  return out.filter((e) => { const b = e.getBoundingClientRect(); return b.width > 0 && b.height > 0; }); })()`;
const FIND = {
  organize: `${DEEP}.find((e) => e.id === 'menuButton')`,
  addFolder: `${DEEP}.find((e) => e.matches('button.dropdown-item') && /^add (new )?folder$/i.test(e.textContent.trim()))`,
  name: `${DEEP}.find((e) => e.localName === 'input' && e.closest('dialog, cr-input') !== null || e.localName === 'input' && e.getRootNode().host?.localName === 'cr-input')`,
  save: `${DEEP}.find((e) => e.classList.contains('action-button') && /^save$/i.test(e.textContent.trim()))`
};

async function user(port) {
  const browser = await until('Chrome demonstrator connection', () => chromium.connectOverCDP(`http://127.0.0.1:${port}`), 30000);
  const page = await until('Bookmark Manager page', () => browser.contexts()[0].pages().find((p) => p.url().startsWith('chrome://bookmarks')));
  const cdp = await browser.contexts()[0].newCDPSession(page);
  const at = async (key) => {
    let prev = null;
    return until(`Chrome control ${key}`, async () => {
      const { result } = await cdp.send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const e = ${FIND[key]}; if (!e) return null; const b = e.getBoundingClientRect(); return { x: b.x + b.width / 2, y: b.y + b.height / 2 }; })()` });
      const p = result.value, settled = p && prev && Math.abs(p.x - prev.x) + Math.abs(p.y - prev.y) < 1;
      prev = p;
      return settled && p;
    }, 10000);
  };
  const click = async (key) => {
    const { x, y } = await at(key);
    for (const type of ['mousePressed', 'mouseReleased']) await cdp.send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
  };
  return {
    version: browser.version(),
    async demonstrate(name) {
      await click('organize'); await click('addFolder'); await click('name');
      await cdp.send('Input.insertText', { text: name });
      await sleep(300);
      await click('save');
    },
    async resize(bounds) {
      const { windowId } = await cdp.send('Browser.getWindowForTarget');
      await cdp.send('Browser.setWindowBounds', { windowId, bounds });
    },
    async shot(file) { const r = await cdp.send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(file, Buffer.from(r.data, 'base64')); },
    // Dropping the CDP connection leaves the app's Chrome running.
    close: () => browser.close().catch(() => {})
  };
}

module.exports = async function chrome(s) {
  const port = await freePort();
  s.env.SKYGLIDE_E2E_CDP_PORT = String(port);
  const bar = () => {
    const data = JSON.parse(fs.readFileSync(path.join(s.data, 'chrome-profile', 'Default', 'Bookmarks'), 'utf8'));
    return data.roots.bookmark_bar.children.filter((c) => c.type === 'folder').map((c) => c.name);
  };
  const barIs = (want) => until(`Bookmarks file to contain ${want.join(', ')}`, () => { const b = bar(); return JSON.stringify(b) === JSON.stringify(want) && b; }, 20000);

  await s.launch();
  await s.workspace.getByTestId('onboard-start').click();
  await s.workspace.getByTestId('page-home').waitFor();

  let u;
  const taught = await s.teach('chrome-bookmarks', async () => {
    u = await user(port);
    s.report.chrome = u.version;
    await u.demonstrate('مثال الشرح');
    await until('effect to be observed', async () => (await s.state()).recording.effect, 10000);
  }, { name: 'مجلد في المفضلة' });
  await barIs(['مثال الشرح']);
  assert.equal(taught.version.scope.parentKey, 'bookmark_bar');
  assert.equal(taught.version.steps.length, 4, taught.version.route);
  s.check('Real Chrome demonstration was recorded, reviewed and saved', { chrome: u.version, route: taught.version.route, steps: taught.version.steps });

  // Correct before Save
  await s.hold(9000);
  await s.say('سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي');
  const old = (await s.task('approval', 60000)).plan.token;
  await s.overlay.getByTestId('approve').click();
  await s.atCommit();
  await u.shot(path.join(s.out, 'chrome-before-correction.png'));
  await s.say('لا، سمّه مصادري');
  const revised = await s.task('approval');
  assert.equal(revised.plan.args.folder_name, 'مصادري');
  assert.equal((await s.invoke('task:approve', old)).code, 'stale_approval');
  await s.hold(300);
  await s.overlay.getByTestId('approve').click();
  const fixed = await s.task('verified', 60000);
  assert.deepEqual(await barIs(['مثال الشرح', 'مصادري']), ['مثال الشرح', 'مصادري']);
  assert.ok(fixed.verification.channels.some((c) => c.independent && c.ok && c.source.includes('on disk')));
  await u.shot(path.join(s.out, 'chrome-after-correction.png'));
  await s.shot('chrome-verified');
  s.check('Chrome holds exactly one «مصادري» and no «دراستي»', { file: bar(), trace: fixed.trace, verification: fixed.verification });

  // Stop before Save
  await s.hold(9000);
  await s.say('سوّي مجلد بالمفضلة باسم لا يُحفظ');
  await s.task('approval');
  await s.overlay.getByTestId('approve').click();
  await s.atCommit();
  await s.overlay.getByTestId('stop').click();
  const stopped = await until('stop check', async () => { const t = (await s.state()).task; return t.state === 'stopped' && t.stopCheck && t; });
  assert.equal(stopped.stopCheck.newFolders, 0);
  await sleep(4000); // longer than Chrome's own save delay
  assert.deepEqual(bar(), ['مثال الشرح', 'مصادري']);
  s.check('Stop before Save left Chrome unchanged', { file: bar(), stopCheck: stopped.stopCheck });

  // Restart, unseen name, moved and resized window
  await u.close();
  await s.restart();
  assert.equal((await s.state()).skills.length, 1);
  await s.hold(1500);
  await s.say('سوّي لي مجلد بالمفضلة باسم مشاريعي');
  await s.task('approval', 60000);
  u = await user(port);
  await u.resize({ left: 120, top: 90, width: 860, height: 620 });
  await s.overlay.getByTestId('approve').click();
  const held = await s.task('verified', 60000);
  assert.deepEqual(await barIs(['مثال الشرح', 'مصادري', 'مشاريعي']), ['مثال الشرح', 'مصادري', 'مشاريعي']);
  await u.shot(path.join(s.out, 'chrome-held-out.png'));
  await s.shot('chrome-held-out');
  s.check('After restart the skill ran with an unseen name in a moved, resized window', { file: bar(), trace: held.trace, verification: held.verification });

  // Duplicate, then a window closed before Save
  await s.say('سوّي لي مجلد بالمفضلة باسم مشاريعي');
  assert.equal((await s.task('clarify')).missing.slot, 'duplicate');
  await s.overlay.getByTestId('stop').click();
  await s.task('stopped');
  s.check('An existing Chrome folder with the same name asks first', {});
  await u.close();
};
module.exports.demonstrator = user;
