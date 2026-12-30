'use strict';
const path = require('node:path');
const { FolderAdapter, fail } = require('./folder-adapter');
const { Surface, sleep } = require('./surface');

/** Local offline board with two real routes (menu and toolbar) to the same outcome. */
class PracticeAdapter extends FolderAdapter {
  app = 'practice-board';
  constructor({ BrowserWindow, icon }) { super(); this.BrowserWindow = BrowserWindow; this.icon = icon; this.win = null; }

  isOpen() { return !!this.win && !this.win.isDestroyed(); }
  async open() {
    if (this.isOpen()) { this.win.showInactive(); return; }
    const win = new this.BrowserWindow({
      width: 900, height: 620, x: 60, y: 60, title: 'SkyGlide Practice Board', icon: this.icon, autoHideMenuBar: true,
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, backgroundThrottling: false }
    });
    this.win = win;
    win.on('closed', () => { if (this.win === win) this.win = null; });
    win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    await win.loadFile(path.join(__dirname, '..', 'practice', 'board.html'));
    win.webContents.debugger.attach('1.3');
    this.s = new Surface((m, p) => {
      if (win.isDestroyed()) return Promise.reject(fail('target_closed'));
      return win.webContents.debugger.sendCommand(m, p);
    });
  }
  surface() { if (!this.isOpen()) throw fail('target_closed'); return this.s; }
  async close() { if (this.isOpen()) this.win.destroy(); }

  async gotoScope(parentId) {
    const s = this.surface();
    if (this.win.isMinimized()) this.win.restore();
    this.win.showInactive();
    this.win.moveTop();
    await s.eval('window.__stale = true');
    await s.send('Page.reload');
    const end = Date.now() + 8000;
    while (Date.now() < end) {
      if (await s.eval('!window.__stale && document.readyState === "complete" && !!window.board').catch(() => false)) {
        await s.eval(`window.board.select(${JSON.stringify(parentId)})`);
        return;
      }
      await sleep(80);
    }
    throw fail('target_not_ready');
  }
  async reset() { await this.open(); await this.surface().eval('window.board.reset()'); }
  async observe() { return { source: 'practice board (page state)', ...(await this.surface().eval('window.board.state()')) }; }
  /** Persisted copy, read apart from the model the page keeps in memory. */
  async observeIndependent() { return { source: 'practice board (stored state)', ...(await this.surface().eval('window.board.stored()')) }; }
}

module.exports = { PracticeAdapter };
