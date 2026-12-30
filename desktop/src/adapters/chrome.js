'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { FolderAdapter, fail } = require('./folder-adapter');
const { Surface, sleep } = require('./surface');

const ROOT_KEYS = { 1: 'bookmark_bar', 2: 'other', 3: 'synced' };
const URL = 'chrome://bookmarks/';

/** Real installed Chrome in a profile owned by SkyGlide. The user's own profile is never opened. */
class ChromeAdapter extends FolderAdapter {
  app = 'chrome-bookmarks';
  independentWait = 20000; // Chrome writes its Bookmarks file a few seconds after a change

  constructor({ profileDir, debugPort }) {
    super();
    this.profileDir = profileDir;
    this.debugPort = debugPort;
    this.context = null;
  }

  isOpen() { return !!(this.context && this.page && !this.page.isClosed()); }

  open() { return (this.opening ||= this.launch().finally(() => { this.opening = null; })); }
  async launch() {
    if (this.isOpen()) { await this.page.bringToFront(); return; }
    if (!this.context) {
      const { chromium } = require('playwright-core');
      fs.mkdirSync(this.profileDir, { recursive: true });
      const args = ['--lang=en-US', '--window-size=1180,760', '--window-position=40,40'];
      if (this.debugPort) args.push(`--remote-debugging-port=${this.debugPort}`); // only set by the e2e demonstrator
      const context = await chromium.launchPersistentContext(this.profileDir, {
        ...(process.env.SKYGLIDE_CHROME ? { executablePath: process.env.SKYGLIDE_CHROME } : { channel: 'chrome' }),
        chromiumSandbox: true, // Playwright turns Chrome's sandbox off unless asked
        headless: false, viewport: null, args, handleSIGINT: false, handleSIGTERM: false, handleSIGHUP: false
      }).catch((e) => { throw fail('chrome_unavailable', e.message); });
      this.context = context;
      this.version = context.browser()?.version() || null;
      context.on('close', () => { if (this.context === context) { this.context = null; this.page = null; this.s = null; } });
    }
    this.page = this.context.pages()[0] || await this.context.newPage();
    const cdp = await this.context.newCDPSession(this.page);
    this.s = new Surface((m, p) => cdp.send(m, p));
    await this.gotoScope('1');
  }
  surface() { if (!this.isOpen()) throw fail('target_closed'); return this.s; }
  async close() { const c = this.context; this.context = null; this.page = null; if (c) await c.close().catch(() => {}); }

  async gotoScope(parentId) {
    const s = this.surface();
    const url = `${URL}?id=${encodeURIComponent(parentId)}`;
    // Leave first, so a page already at this URL is rebuilt and an open dialog is dropped.
    await s.send('Page.navigate', { url: 'about:blank' });
    await s.send('Page.navigate', { url });
    const end = Date.now() + 10000;
    while (Date.now() < end) {
      const ready = await s.eval(`location.href.startsWith(${JSON.stringify(URL)}) && document.readyState === 'complete' && !!document.querySelector('bookmarks-app')?.shadowRoot`).catch(() => false);
      if (ready) { await sleep(300); return; }
      await sleep(100);
    }
    throw fail('target_not_ready', 'Bookmark Manager did not load');
  }

  async observe() {
    const tree = await this.surface().eval(`new Promise((ok, no) => {
      if (!location.href.startsWith(${JSON.stringify(URL)}) || !window.chrome?.bookmarks?.getTree) return no(new Error('bookmarks API not on this page'));
      chrome.bookmarks.getTree(ok);
    })`);
    const folders = [], parents = [];
    const walk = (node, parent) => {
      if (node.url) return;
      const isRoot = parent && parent.id === '0';
      const key = isRoot ? ROOT_KEYS[node.id] || `root:${node.id}` : `folder:${node.id}`;
      if (parent) parents.push({ id: node.id, key, title: node.title });
      if (parent && !isRoot) folders.push({ id: node.id, title: node.title, parentId: parent.id, parentTitle: parent.title, parentKey: parent.key });
      for (const c of node.children || []) walk(c, { id: node.id, title: node.title, key });
    };
    for (const n of tree) walk(n, null);
    return { source: 'chrome.bookmarks API (live profile)', folders, parents };
  }

  /** Reads Chrome's own file on disk, without going through the page SkyGlide operated. */
  async observeIndependent() {
    const file = path.join(this.profileDir, 'Default', 'Bookmarks');
    const data = JSON.parse(await fs.promises.readFile(file, 'utf8'));
    const folders = [];
    const walk = (node, parent) => {
      if (node.type !== 'folder') return;
      if (parent) folders.push({ id: node.id, title: node.name, parentId: parent.id, parentTitle: parent.name });
      for (const c of node.children || []) walk(c, node);
    };
    for (const root of Object.values(data.roots)) if (root && root.type === 'folder') walk(root, null);
    return { source: 'Chrome profile Bookmarks file on disk', folders, parents: [] };
  }
}

module.exports = { ChromeAdapter };
