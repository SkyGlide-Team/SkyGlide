'use strict';
// The original logo must really be drawn: welcome, sidebar (wide and narrow), overlay, after a restart.
const assert = require('node:assert/strict');

module.exports = async (s) => {
  const drawn = (page, selector) => page.locator(selector).first().evaluate((e) => {
    const r = e.getBoundingClientRect();
    return { loaded: e.complete && e.naturalWidth > 0, source: e.src.slice(e.src.lastIndexOf('brand/')), width: Math.round(r.width), height: Math.round(r.height), inside: r.right <= innerWidth + 1 && r.left >= -1 && r.bottom <= innerHeight + 1 && r.top >= -1 };
  });
  const check = async (page, selector, where) => {
    const logo = await drawn(page, selector);
    assert.ok(logo.loaded && logo.width > 20 && logo.height > 20 && logo.inside, `${where}: ${JSON.stringify(logo)}`);
    return logo;
  };
  const sidebar = async (width) => {
    await s.app.evaluate(({ BrowserWindow }, w) => { const b = BrowserWindow.getAllWindows().find((x) => x.getTitle() === 'SkyGlide'); b.setSize(w, 800); }, width);
    await new Promise((r) => setTimeout(r, 500));
    const logo = await check(s.workspace, '.logo img', `sidebar ${width}`);
    const wordmark = await s.workspace.locator('.logo .word').isVisible();
    await s.workspace.screenshot({ path: `${s.out}/sidebar-${width}.png` });
    return { ...logo, wordmark };
  };

  await s.launch();
  s.check('Welcome page shows the plane', await check(s.workspace, '.hero-plane', 'welcome'));
  s.check('Floating overlay shows the plane', await check(s.overlay, '#pill .plane', 'overlay'));
  await s.shot('first-start');
  await s.workspace.getByTestId('try-practice').click();
  s.check('Workspace sidebar, wide: plane and SkyGlide wordmark', await sidebar(1300));
  s.check('Workspace sidebar, narrow: plane (wordmark is hidden by design)', await sidebar(800));
  await s.restart();
  await s.workspace.locator('.logo img').waitFor();
  s.check('After a restart: sidebar', await sidebar(1300));
  s.check('After a restart: overlay', await check(s.overlay, '#pill .plane', 'overlay after restart'));
  await s.shot('after-restart');
};
