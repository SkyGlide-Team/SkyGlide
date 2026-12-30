'use strict';
const { installSource } = require('./semantic');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function withTimeout(promise, ms, code) {
  let timer;
  return Promise.race([
    promise,
    new Promise((_, reject) => { timer = setTimeout(() => reject(Object.assign(new Error(code), { code })), ms); })
  ]).finally(() => clearTimeout(timer));
}

/** One approved page, driven by CDP. `send(method, params)` is the only channel to it. */
class Surface {
  constructor(send) { this.raw = send; }
  send(method, params = {}, ms = 8000) { return withTimeout(Promise.resolve(this.raw(method, params)), ms, 'target_timeout'); }

  async eval(expression) {
    const r = await this.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) {
      throw Object.assign(new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text), { code: 'page_error' });
    }
    return r.result.value;
  }
  async sg(method, ...args) {
    await this.eval(installSource);
    return this.eval(`window.__skyglide.${method}(${args.map((a) => JSON.stringify(a)).join(',')})`);
  }

  /** Wait until the description matches exactly one enabled, unobstructed, settled control. */
  async locate(target, { guard = () => {}, timeout = 6000 } = {}) {
    const end = Date.now() + timeout;
    let last = { count: 0 }, prev = null;
    while (Date.now() < end) {
      guard();
      last = await this.sg('resolve', target);
      guard();
      if (last.count === 1 && !last.disabled && last.hit) {
        if (prev && Math.abs(prev.x - last.x) < 1 && Math.abs(prev.y - last.y) < 1) return last;
        prev = last;
      } else prev = null;
      await sleep(80);
    }
    const code = last.count > 1 ? 'target_ambiguous' : last.count === 0 ? 'target_not_found' : 'target_not_ready';
    throw Object.assign(new Error(`${code}: ${target.role} "${target.name}"`), { code });
  }

  async clickAt({ x, y }) {
    await this.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    await this.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
    await this.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 });
  }
  async enter() {
    const key = { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 };
    await this.send('Input.dispatchKeyEvent', { type: 'keyDown', text: '\r', unmodifiedText: '\r', ...key });
    await this.send('Input.dispatchKeyEvent', { type: 'keyUp', ...key });
  }
  async fill(target, value, opts) {
    await this.locate(target, opts);
    if (!(await this.sg('focusAll', target))) throw Object.assign(new Error('target_not_found'), { code: 'target_not_found' });
    opts?.guard?.();
    await this.send('Input.insertText', { text: value });
    const now = await this.sg('resolve', target);
    if (now.value !== value) throw Object.assign(new Error('typed value differs from the approved value'), { code: 'value_mismatch' });
  }
  async screenshot() {
    const r = await this.send('Page.captureScreenshot', { format: 'jpeg', quality: 60 }, 4000);
    return Buffer.from(r.data, 'base64');
  }
}

module.exports = { Surface, sleep, withTimeout };
