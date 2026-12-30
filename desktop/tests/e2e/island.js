'use strict';
// The floating island stays visible as long as the app runs and goes away when it quits.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { until, sleep } = require('./harness');
const { ps } = require('./live');

module.exports = async (s) => {
  const island = () => s.app.evaluate(({ BrowserWindow }) => {
    const w = BrowserWindow.getAllWindows().find((x) => x.webContents.getURL().includes('overlay.html'));
    return { visible: w.isVisible(), minimized: w.isMinimized(), onTop: w.isAlwaysOnTop(), focused: w.isFocused() };
  });
  const shown = async (after) => {
    await sleep(700);
    const state = await island();
    assert.ok(state.visible && !state.minimized && state.onTop, `${after}: ${JSON.stringify(state)}`);
    const logo = await s.overlay.locator('#pill .plane').evaluate((e) => e.naturalWidth > 0 && e.getBoundingClientRect().width > 20);
    assert.ok(logo, `${after}: the logo is not drawn`);
    return state;
  };
  const onIsland = (action) => s.app.evaluate(({ BrowserWindow }, a) => BrowserWindow.getAllWindows().find((x) => x.webContents.getURL().includes('overlay.html'))[a](), action);
  const onWorkspace = (action) => s.app.evaluate(({ BrowserWindow }, a) => BrowserWindow.getAllWindows().find((x) => x.webContents.getURL().includes('app.html'))?.[a](), action);
  const calculators = () => ['ApplicationFrameHost', 'CalculatorApp'].flatMap((n) => JSON.parse(ps('window.ps1', ['-Handles', n]) || '[]'));
  const before = calculators();
  try {
    await s.launch();
    s.check('Launch: island visible with the logo', await shown('launch'));
    const seen = JSON.parse(ps('window.ps1', ['-Contains', 'SkyGlide Assistant', '-OwnerPid', String(await s.app.evaluate(() => process.pid)), '-Out', path.join(s.out, 'island.png')]));
    assert.ok(seen, 'Windows does not list a visible island window');
    s.check('Windows itself lists the island as a visible window', seen);
    assert.equal(await s.overlay.getByTestId('overlay-hide').count(), 0);

    // Compact, no example text, every control still there.
    const bounds = () => s.app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows().find((x) => x.webContents.getURL().includes('overlay.html')).getBounds());
    const idle = await bounds();
    assert.ok(idle.width < 400 && idle.height < 92, `idle island is ${idle.width}x${idle.height}`);
    const field = s.overlay.getByTestId('command');
    assert.equal(await field.getAttribute('placeholder'), '');
    assert.ok(await field.getAttribute('aria-label'));
    for (const id of ['mic', 'send', 'live-toggle', 'overlay-teach', 'overlay-workspace', 'island-grip']) {
      const box = await s.overlay.getByTestId(id).boundingBox();
      assert.ok(box && box.x >= 0 && box.x + box.width <= idle.width + 1, `${id} is outside the island`);
    }
    await s.overlay.screenshot({ path: path.join(s.out, 'idle.png') });
    s.check('Idle island is compact, has no example text and keeps every control', { before: '460x98', now: `${idle.width}x${idle.height}` });

    // It grows for content and shrinks back to the same corner.
    await s.overlay.getByTestId('overlay-teach').click();
    await sleep(500);
    const grown = await bounds();
    const inside = await s.overlay.getByTestId('overlay-teach-practice-board').evaluate((e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; });
    assert.ok(grown.width === 460 && grown.height > idle.height && inside, `expanded island is ${grown.width}x${grown.height}`);
    await s.overlay.screenshot({ path: path.join(s.out, 'expanded.png') });
    await s.overlay.getByTestId('overlay-teach').click();
    await sleep(500);
    assert.deepEqual(await bounds(), idle);
    s.check('Island expands for content and returns to the same compact place', { expanded: `${grown.width}x${grown.height}` });

    // A real mouse drag on the dotted handle.
    const grip = await s.overlay.getByTestId('island-grip').boundingBox();
    const from = { x: idle.x + grip.x + grip.width / 2, y: idle.y + grip.y + grip.height / 2 };
    const [a, b] = await s.app.evaluate(({ screen }, p) => p.map((q) => screen.dipToScreenPoint({ x: Math.round(q.x), y: Math.round(q.y) })), [from, { x: from.x - 260, y: from.y - 220 }]);
    ps('drag.ps1', ['-FromX', String(a.x), '-FromY', String(a.y), '-ToX', String(b.x), '-ToY', String(b.y)]);
    await sleep(800);
    const moved = await bounds();
    assert.ok(idle.x - moved.x > 200 && idle.y - moved.y > 160, `dragging moved ${idle.x - moved.x}, ${idle.y - moved.y}`);
    s.check('The island is dragged with the mouse', { from: idle, to: moved });
    await s.restart();
    await sleep(1200);
    const restored = await bounds();
    assert.ok(Math.abs(restored.x - moved.x) < 4 && Math.abs(restored.y - moved.y) < 4, `restored at ${restored.x},${restored.y}, was ${moved.x},${moved.y}`);
    s.check('The position is kept after a restart', restored);

    // A place saved on a screen that is gone, or larger than today's, comes back into view.
    for (const gone of [{ right: 9000, bottom: 7000 }, { right: -5000, bottom: -4000 }]) {
      await s.close();
      fs.writeFileSync(path.join(s.data, 'island.json'), JSON.stringify(gone));
      await s.launch();
      await sleep(1200);
      const b = await bounds();
      const a = await s.app.evaluate(({ screen }, r) => screen.getDisplayMatching(r).workArea, b);
      assert.ok(b.x >= a.x && b.y >= a.y && b.x + b.width <= a.x + a.width && b.y + b.height <= a.y + a.height, `off screen: ${JSON.stringify(b)} outside ${JSON.stringify(a)}`);
      s.check('A saved off-screen position is brought inside the work area', { saved: gone, shown: b });
    }

    await onWorkspace('minimize');
    s.check('Workspace minimized: island stays', await shown('workspace minimize'));
    await onWorkspace('close');
    s.check('Workspace closed: island stays, app keeps running', await shown('workspace close'));

    await s.overlay.getByTestId('command').fill('افتحي الحاسبة');
    await s.overlay.getByTestId('command').press('Enter');
    await until('Calculator', async () => calculators().some((h) => !before.includes(h)), 40000);
    const state = await shown('another app opened');
    s.check('Another app opened and took focus: island stays on top without taking focus back', state);

    for (const attempt of ['minimize', 'hide', 'close']) {
      await onIsland(attempt);
      await shown(`island ${attempt}`);
    }
    await s.overlay.getByTestId('command').press('Escape');
    s.check('Minimize, hide, close and Escape leave the island on screen', await shown('escape'));

    await s.restart();
    s.check('After a restart: island visible', await shown('restart'));

    const child = s.app.process(), own = await s.app.evaluate(() => process.pid);
    const exited = new Promise((resolve) => child.once('exit', () => resolve(true)));
    await s.app.evaluate(({ app }) => { setTimeout(() => app.quit(), 100); });
    assert.ok(await Promise.race([exited, sleep(15000).then(() => false)]), 'the app did not exit');
    s.app = null;
    assert.equal(JSON.parse(ps('window.ps1', ['-Contains', 'SkyGlide Assistant', '-OwnerPid', String(own), '-Out', path.join(s.out, 'after-exit.png')]))?.process || null, null);
    s.check('Explicit exit removed the island', {});
  } finally {
    for (const h of calculators().filter((w) => !before.includes(w))) ps('window.ps1', ['-Close', h]);
  }
};
