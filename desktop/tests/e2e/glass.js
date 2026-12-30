'use strict';
// Startup with the workspace and the island above it, and the frosted panel photographed on the real screen over real programs.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const { until, sleep } = require('./harness');
const { ps } = require('./live');

const EDGE = ['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'].find((p) => fs.existsSync(p));
const TEXT = 'Quarterly notes and figures 0123456789. '.repeat(260);

module.exports = async (s) => {
  const tag = `skyglide-glass-${Date.now()}`, opened = [];
  const windows = () => s.app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows().map((w) => ({ url: w.webContents.getURL().split('/').pop().split('#')[0], visible: w.isVisible(), top: w.isAlwaysOnTop(), ...w.getBounds() })));
  const win = async (file) => (await windows()).find((w) => w.url === file);
  const call = (c, a) => s.overlay.evaluate(([x, y]) => window.sky.invoke(x, y), [c, a]);
  const pixels = (r) => s.app.evaluate(({ screen }, d) => { const p = screen.dipToScreenRect(null, d); return { x: p.x, y: p.y, width: p.width, height: p.height }; }, r);
  const look = async (file) => s.app.evaluate(({ nativeImage }, f) => { const i = nativeImage.createFromPath(f), z = i.getSize(1); return { w: z.width, h: z.height, data: i.toBitmap().toString('base64') }; }, file).then((i) => ({ ...i, data: Buffer.from(i.data, 'base64') }));
  const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
  let own;
  const photo = async (r, name, backdrop) => {
    const p = await pixels(r), file = path.join(s.out, `${name}.png`);
    const said = ps('screen.ps1', ['-Shot', '1', '-X', String(p.x), '-Y', String(p.y), '-W', String(p.width), '-H', String(p.height), '-Owners', [own, backdrop.pid].join(','), '-Out', file]);
    assert.equal(said, 'saved', `${name}: another program's window is in the way`);
    return file;
  };
  try {
    // ---- startup
    await s.launch();
    assert.ok((await win('app.html'))?.visible, 'the introduction did not open on the first start');
    await s.workspace.getByTestId('onboard-start').click();
    await until('the introduction to be over', async () => (await call('state:get')).settings.onboarded);
    await s.close();
    const area = { right: 980, bottom: 740 };
    fs.writeFileSync(path.join(s.data, 'island.json'), JSON.stringify(area));
    const began = Date.now();
    await s.launch({ workspace: false });
    const ms = Date.now() - began;
    await sleep(2500);
    const all = await windows(), isle = all.find((w) => w.url === 'overlay.html');
    assert.ok(isle.visible && isle.top && all.filter((w) => w.url === 'app.html' && w.visible && !w.top).length === 1 && all.filter((w) => w.url === 'overlay.html').length === 1, JSON.stringify(all));
    assert.ok(!all.some((w) => w.url === 'glass.html' && w.visible), 'the glass shows without a panel');
    s.check('Startup after the introduction: one workspace, and the island on top of it', { usableAfterMs: ms, windows: all });
    await s.overlay.getByTestId('overlay-workspace').click();
    await until('the workspace', async () => (await win('app.html'))?.visible);
    await s.app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows().find((w) => w.webContents.getURL().includes('app.html')).close());
    await sleep(500);
    assert.ok((await win('overlay.html')).visible && !(await win('app.html'))?.visible);
    s.check('The island button reuses the workspace; the island stays after it is closed', {});

    // ---- programs to stand behind the panel
    own = await s.app.evaluate(() => process.pid);
    const page = (name, css) => { const f = path.join(s.dataDir, `${name}.html`); fs.writeFileSync(f, `<title>${tag}-${name}</title><body style="margin:24px;font:18px Segoe UI;${css}">${TEXT}`); return f; };
    const art = path.join(s.dataDir, `${tag}-colour.png`);
    fs.writeFileSync(art, Buffer.from(await s.app.evaluate(({ nativeImage }) => {
      const w = 1500, h = 1200, b = Buffer.alloc(w * h * 4), c = [[40, 40, 235], [255, 255, 255], [215, 60, 30], [0, 215, 255], [90, 190, 40], [20, 20, 20]];
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) b.set([...c[(Math.floor(x / 60) + Math.floor(y / 150)) % 6], 255], (y * w + x) * 4);
      return nativeImage.createFromBitmap(b, { width: w, height: h }).toPNG().toString('base64');
    }), 'base64'));
    const backdrops = {};
    const open = async (name, exe, args) => { spawn(exe, args, { detached: true, stdio: 'ignore' }).unref(); backdrops[name] = await until(`the ${name} window`, () => JSON.parse(ps('screen.ps1', ['-Find', `${tag}-${name}`])), 40000); opened.push(backdrops[name]); };
    const edge = (name, css) => open(name, EDGE, [`--user-data-dir=${path.join(s.dataDir, `edge-${name}`)}`, '--no-first-run', '--no-default-browser-check', '--disable-sync', `--app=file:///${page(name, css).replace(/\\/g, '/')}`]);
    await edge('light', 'background:#fff;color:#111');
    await edge('dark', 'background:#101014;color:#eee');
    await open('colour', 'mspaint.exe', [art]);

    // ---- the panel over each of them, in both themes
    const work = await s.app.evaluate(({ screen }) => screen.getPrimaryDisplay().workArea);
    const frame = { x: 440, y: 40, width: 560, height: Math.min(715, work.y + work.height - 44) }, results = {};
    for (const theme of ['dark', 'light']) {
      await call('settings:set', { theme });
      for (const [name, b] of Object.entries(backdrops)) {
        const p = await pixels({ x: 400, y: 20, width: 640, height: 760 });
        ps('screen.ps1', ['-Place', b.handle, '-X', String(p.x), '-Y', String(p.y), '-W', String(p.width), '-H', String(p.height)]);
        await sleep(700);
        const id = `${theme}-over-${name}`;
        await photo(frame, `island-${id}`, b);
        await s.overlay.getByTestId('overlay-permissions').click();
        await until('the glass', async () => (await win('glass.html'))?.visible);
        await sleep(900);
        await photo(frame, `panel-${id}`, b);
        const chat = await s.overlay.locator('#chat').boundingBox(), o = await win('overlay.html'), g = await win('glass.html');
        const want = { x: o.x + chat.x, y: o.y + chat.y, width: chat.width, height: chat.height };
        for (const k of Object.keys(want)) assert.ok(Math.abs(g[k] - want[k]) <= 1.5, `${id}: the glass is not behind the panel: ${JSON.stringify({ g, want })}`);
        const pill = await s.overlay.locator('#pill').boundingBox();
        assert.ok(g.y + g.height <= o.y + pill.y, 'the glass reaches under the island');
        // Without its content the pane shows what the text is read against.
        await s.overlay.evaluate(() => { document.getElementById('panel').style.visibility = 'hidden'; });
        await sleep(300);
        const bare = await look(await photo({ x: g.x + 12, y: g.y + 12, width: g.width - 24, height: g.height - 24 }, `pane-${id}`, b));
        await s.overlay.evaluate(() => { document.getElementById('panel').style.visibility = ''; });
        const colours = await s.overlay.evaluate(() => { const e = document.getElementById('chat'), out = {}; for (const k of ['text', 'sub', 'hint', 'brand']) { const i = document.createElement('i'); i.style.color = `var(--sg-${k})`; e.append(i); out[k] = getComputedStyle(i).color.match(/\d+/g).slice(0, 3).map(Number); i.remove(); } return out; });
        const at = (x, y) => { const i = (y * bare.w + x) * 4; return [bare.data[i + 2], bare.data[i + 1], bare.data[i]]; };
        const worst = Object.fromEntries(Object.keys(colours).map((k) => [k, 99]));
        let edgeStep = 0, lo = 255, hi = 0;
        for (let y = 0; y < bare.h; y += 5) for (let x = 3; x < bare.w; x += 3) {
          const c = at(x, y), l = (c[0] + c[1] + c[2]) / 3, before = at(x - 3, y);
          lo = Math.min(lo, l); hi = Math.max(hi, l);
          edgeStep = Math.max(edgeStep, ...c.map((v, i) => Math.abs(v - before[i])));
          for (const k of Object.keys(colours)) worst[k] = Math.min(worst[k], contrast(colours[k], c));
        }
        results[id] = { worstContrast: Object.fromEntries(Object.entries(worst).map(([k, v]) => [k, Number(v.toFixed(2))])), sharpestEdge: edgeStep, brightness: [Math.round(lo), Math.round(hi)] };
        await s.overlay.getByTestId('overlay-permissions').click(); // one card at a time
        await s.overlay.getByTestId('overlay-teach').click();
        await s.overlay.getByTestId('overlay-teach-practice-board').waitFor();
        await sleep(600);
        await photo(frame, `teach-${id}`, b);
        await s.overlay.getByTestId('overlay-teach').click();
        await until('the glass to go', async () => !(await win('glass.html')).visible);
      }
    }
    s.report.glass = results;
    console.log(JSON.stringify(results, null, 1));
    s.check('Photographed on the real screen over a light page, a dark page and a colourful picture, in both themes', Object.keys(results));
    for (const [id, r] of Object.entries(results)) {
      assert.ok(r.worstContrast.text >= 7 && r.worstContrast.sub >= 4.5 && r.worstContrast.hint >= 4.5, `${id}: text is hard to read ${JSON.stringify(r)}`);
      assert.ok(r.sharpestEdge < 40, `${id}: what is behind is not blurred ${JSON.stringify(r)}`);
    }
    for (const theme of ['dark', 'light']) assert.ok(results[`${theme}-over-colour`].brightness[1] - results[`${theme}-over-colour`].brightness[0] > 6, `${theme}: nothing shines through`);
    s.check('What is behind shines through blurred, and the text stays readable at its worst point', results);
  } finally {
    for (const b of opened) ps('window.ps1', ['-Close', b.handle]);
  }
};
