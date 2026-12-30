'use strict';
const { app, BrowserWindow, Tray, Menu, ipcMain, globalShortcut, screen, shell, dialog, session, nativeImage, nativeTheme } = require('electron');
const path = require('node:path');
const os = require('node:os');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const { SkillStore, RunStore, readJson, writeJson } = require('../core/store');
const { TaskManager } = require('../core/tasks');
const { Recorder } = require('../core/recorder');
const { ChromeAdapter } = require('../adapters/chrome');
const { PracticeAdapter } = require('../adapters/practice');
const { ExcelAdapter, ensureSamples } = require('../adapters/excel');
const providers = require('./providers');
const { createDesktop } = require('../direct/desktop');
const { LiveDesktop } = require('./live-desktop');
const { NativeHost } = require('../agent/host');
const { Agent } = require('../agent/agent');
const { syncParams, routeOf } = require('../agent/workflow');
const prompt = require('../agent/prompt');

if (process.env.SKYGLIDE_DATA_DIR) app.setPath('userData', path.resolve(process.env.SKYGLIDE_DATA_DIR));
providers.configureLocalFile(providerFile());

/**
 * Where the optional provider settings live. Never inside a shipped build: SKYGLIDE_ENV_FILE alone if
 * it is set, otherwise the first of .env in the app data folder, the file named in provider-location.txt
 * beside SkyGlide.exe, or .env in the source checkout.
 */
function providerFile() {
  // An explicit file is the only one used, also when it is missing: a test must never fall through to a real key.
  if (process.env.SKYGLIDE_ENV_FILE) return path.resolve(process.env.SKYGLIDE_ENV_FILE);
  const beside = path.join(path.dirname(process.execPath), 'provider-location.txt');
  let pointed = null;
  try { pointed = fs.readFileSync(beside, 'utf8').trim(); } catch { /* no pointer file */ }
  const candidates = [path.join(app.getPath('userData'), '.env'), pointed, app.isPackaged ? null : path.join(app.getAppPath(), '.env')];
  return candidates.find((f) => f && fs.existsSync(f)) || path.join(app.getPath('userData'), '.env');
}
// The Practice Board must keep accepting input while another window covers it.
app.commandLine.appendSwitch('disable-features', 'CalculateNativeWinOcclusion');
app.commandLine.appendSwitch('disable-backgrounding-occluded-windows');
const RENDERER =path.join(__dirname, '..', 'renderer');
const ICON = path.join(RENDERER, 'brand', 'plum.ico');

let overlay, workspace, tray, skills, runs, tasks, recorder, adapters, settings, dataDir, live, host;
let quitting = false;
let anchor = null; // the island's bottom-right corner

const DEFAULTS = { lang: 'ar', theme: 'dark', processing: 'local', sight: 'off', excelEngine: 'exceljs', holdMs: 1500, onboarded: false };
function loadSettings() {
  const s = { ...DEFAULTS, ...readJson(path.join(dataDir, 'settings.json'), {}) };
  // Whoever turned live execution on before it had its own switch agreed to exactly that. Streaming the microphone is asked anew.
  s.act ??= s.processing === 'cloud' && s.sight !== 'off';
  s.voice ??= providers.voiceFlag() ? 'on' : 'off';
  return s;
}
const voiceAllowed = () => settings.voice === 'on';
function patchSettings(p) {
  const next = { ...settings };
  if (['ar', 'en'].includes(p.lang)) next.lang = p.lang;
  if (['dark', 'light'].includes(p.theme)) next.theme = p.theme;
  if (['local', 'cloud'].includes(p.processing)) next.processing = p.processing;
  // What the model may see while it works: nothing, the names and text of controls, or pictures of the window too.
  if (['off', 'text', 'full'].includes(p.sight)) next.sight = p.sight;
  if (['on', 'off'].includes(p.voice)) next.voice = p.voice;
  if (typeof p.act === 'boolean') next.act = p.act;
  if (['exceljs', 'excel'].includes(p.excelEngine)) next.excelEngine = p.excelEngine;
  if (Number.isFinite(p.holdMs)) next.holdMs = Math.min(10000, Math.max(0, p.holdMs));
  if (typeof p.onboarded === 'boolean') next.onboarded = p.onboarded;
  const before = settings;
  settings = next;
  writeJson(path.join(dataDir, 'settings.json'), settings);
  nativeTheme.themeSource = settings.theme; // the glass behind the panel follows the app's theme
  // Taking a permission back works at once, also in the middle of a sentence or a step.
  if (before.voice === 'on' && next.voice !== 'on') live?.stop();
  if (tasks?.task?.agent && !tasks.task.plan?.workflow && ((before.act && !next.act) || (before.sight !== 'off' && next.sight === 'off') || (before.processing === 'cloud' && next.processing !== 'cloud'))) tasks.stop();
  broadcast();
}

/** Null when live computer use is allowed, otherwise what is missing. Seeing the screen is its own consent. */
function liveBlocked() {
  if (!providers.status(true).configured) return 'agent_no_provider';
  if (settings.processing !== 'cloud') return 'agent_cloud_off';
  if (settings.sight === 'off') return 'agent_sight_off';
  return settings.act ? null : 'agent_act_off';
}
/** SkyGlide's own windows stay out of every picture, and out of the way of the pointer. */
const shield = {
  async see(fn) {
    const own = [overlay, glass, workspace].filter((w) => w && !w.isDestroyed() && w.isVisible());
    for (const w of own) w.setContentProtection(true);
    await new Promise((r) => setTimeout(r, 40));
    try { return await fn(); } finally { for (const w of own) if (!w.isDestroyed()) w.setContentProtection(false); }
  },
  async act(fn) {
    overlay.setIgnoreMouseEvents(true);
    try { return await fn(); } finally { if (!overlay.isDestroyed()) overlay.setIgnoreMouseEvents(false); }
  }
};

// ---- state -----------------------------------------------------------------------
const listWorkbooks = () => [...new Set([
  ...fs.readdirSync(adapters.excel.workbooksDir).filter((f) => f.endsWith('.xlsx') && !f.startsWith('~$')),
  ...[...adapters.excel.attached.values()].map((f) => path.basename(f))
])];
function snapshot() {
  return {
    settings, provider: providers.status(settings.processing === 'cloud'), task: tasks.view(), recording: recorder.view(),
    live: live?.state || { phase: 'idle' }, liveBlocked: liveBlocked(), glass: !!glass,
    skills: skills.list().map((s) => ({ ...s, versions: s.versions.map((v) => ({ ...v, intact: skills.isIntact(v), verifiedRuns: (s.verified[v.id] || []).length })) })),
    targets: [
      { app: 'desktop', open: true },
      { app: 'chrome-bookmarks', open: adapters['chrome-bookmarks'].isOpen() },
      { app: 'practice-board', open: adapters['practice-board'].isOpen() },
      { app: 'excel', open: true, workbooks: listWorkbooks() }
    ]
  };
}
/** The assistant floats over the user's program while watching, so it is kept out of the recorded pictures. */
let hidden = false;
function hideFromRecording(on) {
  if (on === hidden || !overlay || overlay.isDestroyed()) return;
  hidden = on; for (const w of [overlay, glass]) w?.setContentProtection(on);
}
let queued = false;
function broadcast() {
  if (queued || quitting) return;
  queued = true;
  setTimeout(() => {
    queued = false;
    if (quitting) return;
    const state = snapshot();
    hideFromRecording(state.recording?.app === 'desktop');
    for (const w of [overlay, workspace]) if (w && !w.isDestroyed()) w.webContents.send('state', state);
    if (tasks.task?.state === 'running' || recorder.current) avoidTarget();
  }, 30);
}

// ---- windows ---------------------------------------------------------------------
const webPreferences = { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true };
function harden(win) {
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.webContents.on('will-navigate', (e) => e.preventDefault());
}
function createOverlay() {
  const { workArea: a } = screen.getPrimaryDisplay();
  // The island is remembered by its bottom-right corner, so growing and shrinking leave it in place.
  const saved = readJson(path.join(dataDir, 'island.json'), null);
  anchor = Number.isFinite(saved?.right) && Number.isFinite(saved?.bottom) ? { right: saved.right, bottom: saved.bottom } : { right: a.x + a.width - 12, bottom: a.y + a.height - 12 };
  overlay = new BrowserWindow({
    ...placeIsland(380, 84), frame: false, transparent: true, resizable: false, maximizable: false,
    alwaysOnTop: true, skipTaskbar: true, show: false, hasShadow: false, title: 'SkyGlide Assistant', icon: ICON, webPreferences: { ...webPreferences, backgroundThrottling: false }
  });
  overlay.setAlwaysOnTop(true, 'floating');
  harden(overlay);
  overlay.loadFile(path.join(RENDERER, 'overlay.html'));
  overlay.once('ready-to-show', () => overlay.showInactive());
  // The island stays on screen for as long as the app runs. Only quitting removes it.
  overlay.on('close', (e) => { if (!quitting) e.preventDefault(); });
  const keepShown = () => setImmediate(() => { if (!quitting && !overlay.isDestroyed()) overlay.showInactive(); });
  overlay.on('minimize', keepShown);
  overlay.on('hide', keepShown);
  overlay.webContents.on('render-process-gone', () => { if (!quitting) { live?.stop(); overlay.reload(); } });
  // Only a drag by the user moves the remembered place; our own resizing does not.
  let dragged = false;
  overlay.on('will-move', () => { dragged = true; });
  overlay.on('moved', () => {
    if (!dragged) return;
    dragged = false;
    const b = overlay.getBounds();
    anchor = { right: b.x + b.width, bottom: b.y + b.height };
    moveIsland(b.width, b.height); // back inside the work area if it was dropped partly outside
    const kept = overlay.getBounds();
    anchor = { right: kept.x + kept.width, bottom: kept.y + kept.height };
    writeJson(path.join(dataDir, 'island.json'), anchor);
  });
  const refit = () => { if (!overlay.isDestroyed()) { const b = overlay.getBounds(); moveIsland(b.width, b.height); } };
  screen.on('display-metrics-changed', refit);
  screen.on('display-removed', refit);
}
/**
 * The frosted sheet behind the conversation panel. Only Windows can blur other programs, and it does so for a
 * whole window, so the sheet is a window of its own, under the panel and never under the island bar.
 */
let glass = null, sheet = null;
function createGlass() {
  if (process.platform !== 'win32' || Number(os.release().split('.')[2]) < 22621) return; // older Windows keeps the solid panel
  glass = new BrowserWindow({
    width: 440, height: 120, frame: false, show: false, focusable: false, skipTaskbar: true, resizable: false, maximizable: false, minimizable: false,
    alwaysOnTop: true, backgroundMaterial: 'acrylic', backgroundColor: '#00000000', title: 'SkyGlide Panel', webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false }
  });
  glass.setAlwaysOnTop(true, 'floating');
  glass.setIgnoreMouseEvents(true);
  harden(glass);
  glass.loadFile(path.join(RENDERER, 'glass.html'));
  glass.on('close', (e) => { if (!quitting) e.preventDefault(); });
  overlay.on('move', layGlass);
  overlay.on('resize', layGlass);
}
/** Keeps the sheet exactly behind the panel, whatever size it has and wherever the island is dragged. */
function layGlass() {
  if (!glass || glass.isDestroyed() || overlay.isDestroyed()) return;
  if (!sheet) { if (glass.isVisible()) glass.hide(); return; }
  const o = overlay.getBounds(), top = Math.max(o.y, o.y + o.height - sheet.bottom - sheet.height);
  const next = { x: o.x + sheet.side, y: top, width: o.width - sheet.side * 2, height: o.y + o.height - sheet.bottom - top };
  const now = glass.getBounds();
  if (['x', 'y', 'width', 'height'].some((k) => now[k] !== next[k])) {
    glass.setBounds(next);
    if (glass.getBounds().height !== next.height) { glass.setResizable(true); glass.setBounds(next); glass.setResizable(false); }
  }
  if (!glass.isVisible()) { glass.showInactive(); overlay.moveTop(); }
}
/** The island's bounds for a size, kept inside the work area of the screen it was left on. */
function placeIsland(width, height) {
  const { workArea: a } = screen.getDisplayNearestPoint({ x: Math.round(anchor.right - 20), y: Math.round(anchor.bottom - 20) });
  const within = (value, low, high) => Math.round(Math.max(low, Math.min(value, high)));
  return { x: within(anchor.right - width, a.x, a.x + a.width - width), y: within(anchor.bottom - height, a.y, a.y + a.height - height), width, height };
}
function moveIsland(width, height) {
  const next = placeIsland(width, height);
  const fits = () => { const b = overlay.getBounds(); return Math.abs(b.width - next.width) < 3 && Math.abs(b.height - next.height) < 3; };
  overlay.setBounds(next);
  if (fits()) return;
  // Windows can ignore a new size for a window that is not resizable.
  overlay.setResizable(true);
  overlay.setBounds(next);
  overlay.setResizable(false);
}
function sizeOverlay({ width, height, panel } = {}) {
  sheet = panel && [panel.height, panel.bottom, panel.side].every(Number.isFinite) && panel.height > 20 ? { height: Math.round(panel.height), bottom: Math.round(panel.bottom), side: Math.round(panel.side) } : null;
  const w = Math.min(460, Math.max(240, Math.round(width) || 460));
  const h = Math.min(640, Math.max(72, Math.round(height) || 90));
  const b = overlay.getBounds(), next = placeIsland(w, h);
  if (b.x !== next.x || b.y !== next.y || b.width !== w || b.height !== h) moveIsland(w, h);
  layGlass();
}
/** Keep clear of the Practice Board. Chrome opens top-left, away from the dock position. */
function avoidTarget() {
  const board = adapters['practice-board'];
  if (!board.isOpen() || !overlay.isVisible()) return;
  const t = board.win.getBounds(), b = overlay.getBounds();
  if (!(b.x < t.x + t.width && b.x + b.width > t.x && b.y < t.y + t.height && b.y + b.height > t.y)) return;
  const { workArea: a } = screen.getDisplayMatching(t);
  const x = t.x + t.width + b.width + 8 <= a.x + a.width ? t.x + t.width + 8 : t.x - b.width - 8 >= a.x ? t.x - b.width - 8 : null;
  if (x !== null) { anchor = { ...anchor, right: x + b.width }; overlay.setBounds({ ...b, x }); }
}
function focusOverlay() {
  overlay.show(); overlay.focus();
  overlay.webContents.send('focus-command');
}
function openWorkspace(page) {
  if (!workspace || workspace.isDestroyed()) {
    const { workAreaSize: a } = screen.getPrimaryDisplay();
    workspace = new BrowserWindow({
      width: Math.min(1440, a.width), height: Math.min(960, a.height), minWidth: 760, minHeight: 560, title: 'SkyGlide', icon: ICON,
      autoHideMenuBar: true, backgroundColor: settings.theme === 'dark' ? '#170D2B' : '#FAF8FF', webPreferences
    });
    harden(workspace);
    workspace.loadFile(path.join(RENDERER, 'app.html'), { hash: page || 'home' });
    return;
  }
  if (workspace.isMinimized()) workspace.restore();
  workspace.show(); workspace.focus();
  if (page) workspace.webContents.send('navigate', page);
}
function createTray() {
  const image = nativeImage.createFromPath(ICON);
  tray = new Tray(image);
  tray.setToolTip('SkyGlide');
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'المساعد العائم  ·  Assistant', click: () => { overlay.showInactive(); } },
    { label: 'مساحة العمل  ·  Workspace', click: () => openWorkspace() },
    { label: 'إيقاف المهمة  ·  Stop', click: () => tasks.stop() },
    { type: 'separator' },
    { label: 'إنهاء  ·  Quit', click: () => app.quit() }
  ]));
  tray.on('click', focusOverlay);
}

// ---- IPC -------------------------------------------------------------------------
const str = (v, max = 2000) => { if (typeof v !== 'string' || v.length > max) throw new Error('bad argument'); return v; };
const targetOf = (name) => { const a = Object.hasOwn(adapters, name) && adapters[name]; if (!a) throw new Error('unknown target'); return a; };
const busy = () => tasks.pending() || tasks.task?.committing;

const handlers = {
  'state:get': () => snapshot(),
  'settings:set': (p) => { patchSettings(p || {}); },
  'window:workspace': (page) => openWorkspace(page && str(page, 40)),
  'window:overlay': () => { overlay.showInactive(); },
  'overlay:size': (size) => { sizeOverlay(size || {}); },
  'live:start': () => live.start(),
  'live:audio': (pcm) => { live.audio(pcm); },
  'live:stop': () => live.stop(),

  'input:onset': () => { tasks.freeze('input'); },
  'command:submit': ({ text, source }) => {
    if (recorder.current) return { ok: false, code: 'recording' };
    return tasks.handleText(str(text), source === 'voice' ? 'voice' : 'text');
  },
  'task:approve': (token) => { if (recorder.current) return { ok: false, code: 'recording' }; return tasks.approve(str(token, 200)); },
  'task:pause': () => tasks.pause(),
  'task:resume': () => tasks.resume(),
  'task:stop': () => tasks.stop(),
  'task:cancel': () => tasks.cancel(),
  'task:clear': () => tasks.clear(),
  'task:choose': ({ slot, id }) => tasks.choose(str(slot, 40), str(id, 300)),
  'task:reconcile': (id) => tasks.reconcile(str(id, 80)),
  'runs:list': () => runs.list().map(({ baseline, ...r }) => r),

  'target:open': async (name) => { const a = targetOf(name); if (a.open) await a.open(); broadcast(); },
  'practice:reset': async () => { if (busy() || recorder.current) return { ok: false, code: 'busy' }; await adapters['practice-board'].reset(); return { ok: true }; },
  'excel:pick': async () => {
    const r = await dialog.showOpenDialog({ properties: ['openFile'], filters: [{ name: 'Excel', extensions: ['xlsx'] }] });
    if (r.canceled) return null;
    const name = adapters.excel.attach(r.filePaths[0]);
    broadcast();
    return name;
  },
  'excel:output': (runId) => {
    const file = runs.get(str(runId, 80))?.verification?.output;
    if (file && path.dirname(file) === adapters.excel.outputDir && fs.existsSync(file)) return shell.openPath(file);
    return null;
  },
  'desktop:output': (runId) => {
    const file = runs.get(str(runId, 80))?.verification?.output;
    if (typeof file !== 'string') return null;
    const relative = path.relative(path.join(dataDir, 'desktop-output'), file);
    if (relative && !relative.startsWith('..') && !path.isAbsolute(relative) && fs.existsSync(file)) return shell.openPath(file);
    return null;
  },

  'teach:start': async ({ app: name, workbook }) => {
    if (busy()) return { ok: false, code: 'busy' };
    const started = await recorder.start(targetOf(name), { workbook: workbook && str(workbook, 260) });
    // The user is about to work in their own program: step out of the way. The assistant keeps Pause and Stop in reach.
    if (name === 'desktop' && recorder.current && workspace && !workspace.isDestroyed()) workspace.minimize();
    return started;
  },
  'teach:open-workbook': () => { const f = recorder.current?.file; return f ? shell.openPath(f) : null; },
  'teach:stop': () => recorder.stop(),
  'teach:cancel': () => recorder.cancel(),
  'teach:pause': (on) => recorder.pause(!!on),
  'teach:frame': ({ id, index }) => recorder.frameUrl(str(id, 60), Number(index)),
  'recordings:list': () => recorder.list(),
  'recordings:get': (id) => recorder.meta(str(id, 60)),
  'recordings:delete': (id) => { recorder.remove(str(id, 60)); },

  'skills:save': (o) => {
    // A saved method is edited from its own version, so this works after its recording was deleted.
    const base = o.fromSkill ? skills.activeVersion(skills.get(str(o.fromSkill, 60))) : recorder.meta(str(o.recordingId, 60))?.candidate;
    if (!base) throw new Error('recording not found');
    const r = skills.saveReviewed({ skillId: o.fromSkill || o.skillId || null, name: str(o.name, 120), aliases: (o.aliases || []).map((a) => str(a, 120)), ...applyEdits(base, o) });
    broadcast();
    return { skillId: r.skill.id, versionId: r.version.id, n: r.version.n };
  },
  'skills:update': ({ id, patch }) => { skills.update(str(id, 60), patch || {}); broadcast(); },
  'skills:remove': (id) => { if (tasks.pending() && tasks.task.skillId === id) throw new Error('skill in use'); skills.remove(str(id, 60)); broadcast(); },
  'skills:reload': () => { skills.reload(); broadcast(); },

  'voice:transcribe': async (bytes) => {
    if (!providers.status(settings.processing === 'cloud').enabled) return { ok: false, code: 'cloud_off' };
    const wav = Buffer.from(bytes);
    if (wav.length > 10 * 1024 * 1024) return { ok: false, code: 'clip_too_long' };
    return { ok: true, text: await providers.transcribe(wav) };
  }
};

/** Review edits reference recorded steps. The renderer cannot invent new actions. */
function applyEdits(candidate, { steps, editedIssues, labels, objective }) {
  const c = JSON.parse(JSON.stringify(candidate));
  let edited = false;
  if (Array.isArray(steps) && c.steps.length) {
    const byId = new Map(c.steps.map((s) => [s.id, s]));
    const next = steps.map((e) => {
      const s = byId.get(e.id);
      if (!s) throw new Error('unknown step');
      byId.delete(e.id);
      const out = { ...s, required: s.commit ? true : e.required !== false };
      if (typeof e.name === 'string' && e.name.trim() && e.name.trim() !== s.target.name) {
        out.target = { ...s.target, name: e.name.trim(), id: null };
        out.provenance = 'user-edited';
      }
      if (typeof e.note === 'string' && e.note.trim()) out.note = e.note.trim().slice(0, 300);
      if (c.goal === 'workflow' && ['fill', 'click'].includes(s.action)) {
        const param = typeof e.param === 'string' && /^value\d+$/.test(e.param) ? e.param : undefined;
        if (param !== s.param) out.provenance = 'user-edited';
        if (param) out.param = param; else delete out.param;
      } else if (e.param === 'folder_name' && s.action === 'fill') { if (!s.param) out.provenance = 'user-edited'; out.param = 'folder_name'; }
      return out;
    });
    edited = JSON.stringify(next) !== JSON.stringify(c.steps);
    c.steps = next;
    if (c.goal === 'workflow') { syncParams(c, labels || {}); c.route = routeOf(c.steps); }
    // Binding the name field by hand resolves this one kind of weak evidence.
    if (editedIssues && next.filter((s) => s.param === 'folder_name').length === 1) c.issues = c.issues.filter((i) => i !== 'name_not_matched');
  }
  if (c.goal === 'workflow' && typeof objective === 'string') c.objective = objective.trim().slice(0, 400);
  return { candidate: c, edited };
}

function registerIpc() {
  const root = pathToFileURL(RENDERER).href + '/';
  for (const [name, fn] of Object.entries(handlers)) {
    ipcMain.handle(name, async (event, arg) => {
      if (!event.senderFrame || !event.senderFrame.url.startsWith(root)) throw new Error('forbidden');
      if (name.startsWith('live:') && event.sender !== overlay?.webContents) throw new Error('forbidden');
      try { return await fn(arg); } catch (e) { return { ok: false, code: e.code || 'error', detail: e.message }; }
    });
  }
}

// ---- lifecycle -------------------------------------------------------------------
if (!app.requestSingleInstanceLock()) app.quit();
else {
  // Before the island exists the first launch is still starting, and it opens both windows itself.
  app.on('second-instance', () => { if (overlay) { openWorkspace(settings.onboarded ? undefined : 'welcome'); overlay.showInactive(); } });
  app.whenReady().then(async () => {
    app.setAppUserModelId('com.skyglide.desktop');
    dataDir = path.join(app.getPath('userData'), 'skyglide-data');
    fs.mkdirSync(dataDir, { recursive: true });
    settings = loadSettings();
    nativeTheme.themeSource = settings.theme;
    if (Number.isFinite(Number(process.env.SKYGLIDE_HOLD_MS)) && process.env.SKYGLIDE_HOLD_MS) settings.holdMs = Number(process.env.SKYGLIDE_HOLD_MS);
    skills = new SkillStore(dataDir);
    runs = new RunStore(dataDir);
    runs.recover();
    const workbooksDir = path.join(dataDir, 'workbooks');
    await ensureSamples(workbooksDir);
    host = new NativeHost({ ignore: () => [process.pid] });
    adapters = {
      desktop: { app: 'desktop', isOpen: () => true },
      'chrome-bookmarks': new ChromeAdapter({ profileDir: path.join(dataDir, 'chrome-profile'), debugPort: Number(process.env.SKYGLIDE_E2E_CDP_PORT) || 0 }),
      'practice-board': new PracticeAdapter({ BrowserWindow, icon: ICON }),
      excel: new ExcelAdapter({ workbooksDir, outputDir: path.join(dataDir, 'output'), engine: () => settings.excelEngine })
    };
    recorder = new Recorder({
      dir: dataDir, onChange: broadcast, host,
      // The same consent covers a demonstration: without it the steps are read on this computer only.
      understand: async (c, frames) => (liveBlocked() ? null : providers.think({
        system: prompt.LEARN(settings.lang), images: settings.sight === 'full' ? frames : [],
        user: c.steps.map((s) => `${prompt.stepLine({ ...s, param: undefined }, {})}${s.target.window ? ` [window ${JSON.stringify(s.target.window)}]` : ''}`).join('\n')
      }))
    });
    const desktop = createDesktop({
      outputDir: path.join(dataDir, 'desktop-output'),
      generateText: async (prompt, signal) => (providers.status(settings.processing === 'cloud').enabled ? providers.composeText(prompt, signal) : null)
    });
    const engine = new Agent({ host, think: providers.think, sight: () => settings.sight, findApp: desktop.findApp, shield, limits: { turns: Number(process.env.SKYGLIDE_AGENT_TURNS) || 45 } });
    desktop.warm(); // listing installed apps is slow, so do it before the first request
    tasks = new TaskManager({
      skills, runs, adapters, settings: () => settings, onChange: broadcast,
      // The request text leaves the computer only if cloud help is on; otherwise the local poem is used.
      desktop,
      live: {
        engine, ready: liveBlocked,
        bind: async (params, text) => JSON.parse(await providers.think({ system: prompt.BIND, user: JSON.stringify({ values: params.map(({ name, label, example }) => ({ name, label, example })), request: text }) })).values || {}
      },
      interpret: (text, active) => (settings.processing === 'cloud' ? providers.interpret(text, active) : Promise.resolve(null))
    });
    live = new LiveDesktop({ consent: voiceAllowed, mayAct: () => settings.act, providers, tasks, settings: () => settings, busy: () => !!recorder.current, onChange: broadcast,
      send: (event) => { if (overlay && !overlay.isDestroyed()) overlay.webContents.send('live-event', event); } });
    // The microphone is available to SkyGlide's own pages only.
    session.defaultSession.setPermissionRequestHandler((wc, permission, done, details) => {
      done(permission === 'media' && [overlay?.webContents, workspace?.webContents].includes(wc) && !(details.mediaTypes || []).includes('video'));
    });
    registerIpc();
    createOverlay();
    createGlass();
    createTray();
    // Every launch opens the workspace with the island above it; the first one starts at the introduction.
    openWorkspace(settings.onboarded ? undefined : 'welcome');
    globalShortcut.register('Control+Shift+Space', focusOverlay);
    // Press to start talking, press again to finish.
    if (!globalShortcut.register('Control+Alt+Space', () => { overlay.show(); overlay.focus(); overlay.webContents.send('live-toggle'); })) {
      console.warn('SkyGlide: Ctrl+Alt+Space is taken by another program.');
    }
    globalShortcut.register('Control+Shift+Backspace', () => tasks.stop());
  }).catch((e) => { console.error(e); app.exit(1); });

  app.on('window-all-closed', () => {}); // stays in the tray
  app.on('before-quit', (e) => {
    if (quitting) return;
    e.preventDefault();
    quitting = true;
    live?.stop();
    tasks?.freeze('quit');
    host?.close();
    globalShortcut.unregisterAll();
    const close = adapters ? adapters['chrome-bookmarks'].close() : Promise.resolve();
    Promise.race([close, new Promise((r) => setTimeout(r, 6000))]).finally(() => app.exit(0));
  });
}
