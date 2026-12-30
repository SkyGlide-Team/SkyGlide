'use strict';
// Taught steps that work on Excel cells: which cell, in which workbook, and what must be there afterwards.
// Everything goes by address through Excel itself. A destination that is not certain is refused.
const fs = require('node:fs');
const path = require('node:path');
const { norm, fold } = require('../core/text');

const fail = (code, detail) => Object.assign(new Error(detail || code), { code });
const ADDRESS = /^(?:[A-Z]{1,3}\d{1,7}(?::[A-Z]{1,3}\d{1,7})?|[A-Z]{1,3}:[A-Z]{1,3}|\d{1,7}:\d{1,7})(?:,[A-Z]{1,3}\d{1,7}(?::[A-Z]{1,3}\d{1,7})?)*$/;
const isExcel = (step) => /^excel$/i.test(step.target.app);
const isCell = (step) => isExcel(step) && step.target.role === 'DataItem' && ['fill', 'click'].includes(step.action) && ADDRESS.test(step.target.name);
const isFormula = (text) => /^\s*=/.test(text || '');

/** The cells a formula depends on, without the text inside quotes. */
const references = (formula) => [...new Set(formula.replace(/"[^"]*"/g, '').match(/(?:(?:'[^']+'|[\p{L}\d_.]+)!)?\$?[A-Z]{1,3}\$?\d{1,7}(?::\$?[A-Z]{1,3}\$?\d{1,7})?(?![\w(])/gu) || [])];

/** Where the method was taught. Skills saved before this was recorded still name it in the window title. */
function home(step) {
  if (step.cell?.book) return { book: step.cell.book, path: step.cell.path, sheet: step.cell.sheet };
  const book = /^(.+?\.(?:xls[xmb]?|csv))(?=\s|$)/i.exec(step.target.window || '')?.[1] || (step.target.window || '').replace(/\s+-\s+(?:Microsoft\s+)?Excel.*$/i, '');
  return { book, path: null, sheet: null, host: step.target.hosts?.[1] || '' };
}
const stem = (name) => norm(name).replace(/\.\w{3,4}$/, '');
/** A workbook or sheet counts as named only after a word that says so: "January" alone may be a value. */
const says = (text, kind, name) => !!name && ['', '"', '«', '“'].some((q) => ` ${text} `.search(new RegExp(`(?:^|\\s)(?:[وبف]|في )?(?:ال)?(?:${kind})\\s+(?:اسم(?:ه|ها)\\s+)?${q}${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?:\\.xls\\w?)?(?=[\\s"»”،,.!؟?]|$)`)) >= 0);

/**
 * The one workbook and sheet a step belongs to, among the windows that are open.
 * @returns {{window,path,book,sheet,adapted?:boolean}|null} null when the taught workbook is not open
 */
function destination(step, books, request = '') {
  const from = home(step), text = norm(request);
  const one = (list) => { if (list.length > 1) throw fail('workbook_ambiguous', list.map((b) => b.path).join(' | ')); return list[0]; };
  const named = one(books.filter((b) => says(text, 'ملف|مصنف|file|workbook', stem(b.book))));
  const same = books.filter((b) => (from.path && b.path.toLowerCase() === from.path.toLowerCase()));
  // "Book1" was never saved, so its name identifies nothing. The only open workbook can stand in for it, but no choice is made between several.
  const unsaved = /^(?:book|مصنف|المصنف)\s?\d+$/i.test(from.book || '');
  const book = named || same[0] || one(books.filter((b) => from.book && stem(b.book) === stem(from.book))) || (unsaved && one(books));
  if (!book) return null;
  const asked = book.sheets.filter((s) => says(text, 'ورقه|شيت|صفحه|sheet|worksheet|tab', norm(s)));
  if (asked.length > 1) throw fail('worksheet_not_found', asked.join(' | '));
  const taught = book.sheets.find((s) => (from.sheet ? s === from.sheet : from.host && (from.host === s || from.host.endsWith(` ${s}`))));
  const sheet = asked[0] || taught || (book.sheets.length === 1 ? book.sheets[0] : null);
  if (!sheet) throw fail('worksheet_not_found', from.sheet || from.host || book.book);
  return { window: book.window, path: book.path, book: book.book, sheet, adapted: book === named || sheet !== taught };
}

/** Rows to move the method by when the request names another row, and every taught cell shares one row. */
function shiftOf(steps, request = '') {
  const said = [...fold(request).text.matchAll(/(?:^|\s)(?:[وب]?(?:ال)?(?:صف|سطر)|row)\s+(?:رقم\s+|number\s+)?(\d{1,7})(?=\D|$)/g)].at(-1);
  if (!said) return 0;
  const rows = new Set(steps.filter(isCell).flatMap((s) => (s.target.name.match(/\d+/g) || ['*'])));
  if (rows.size !== 1 || rows.has('*')) return 0;
  return Number(said[1]) - Number([...rows][0]);
}
/** The request without the words that only say where: "في الصف 6", "in sheet Notes". What is left holds the values. */
function withoutPlace(request) {
  const f = fold(request);
  const at = /(?:^|\s)(?:و?(?:في|علي|من|ب)\s*|(?:in|on|into)\s+(?:the\s+)?)?(?:ال)?(?:(?:صف|سطر|row)\s+(?:رقم\s+|number\s+)?\d{1,7}(?=\D|$)|(?:ورقه|شيت|sheet|worksheet|ملف|مصنف|file|workbook)\s+(?:"[^"]*"|«[^»]*»|“[^”]*”|[^\s،,]+))/.exec(f.text);
  return at ? withoutPlace(`${request.slice(0, f.map[at.index])}${request.slice(f.map[at.index + at[0].length])}`) : request;
}
const moved = (address, by) => (by ? address.replace(/\d+/g, (n) => String(Number(n) + by)) : address);

/** A spoken or typed amount as a number: "٩٥٠", "1,250.5", "950 ريال". Null when it is not one amount. */
function amount(value) {
  const t = fold(String(value)).text.replace(/٬/g, '').replace(/٫/g, '.').replace(/(\d),(?=\d{3}(?:\D|$))/g, '$1').trim();
  const m = /^(-?\d+(?:\.\d+)?)(?:\s*(?:ريال\S*|ر\.س|sar|sr|دولار|درهم|\$))?$/.exec(t);
  return m ? m[1] : null;
}
/** What to enter for a step this time, and as what kind. */
function entry(step, wanted) {
  const text = String(wanted ?? step.example ?? '');
  const numeric = step.param !== undefined && (step.cell ? step.cell.kind === 'number' : amount(step.example ?? '') !== null);
  const n = numeric ? amount(text) : null;
  return n !== null ? { text: n, kind: 'number' } : { text, kind: isFormula(text) ? 'formula' : 'text' };
}
const plain = (f) => String(f ?? '').replace(/\s+/g, '').replace(/@/g, '').toUpperCase();
/** Whether a cell, read back from Excel, holds what was meant. */
function holds(cell, want) {
  if (cell.error) return false;
  if (want.kind === 'formula') return cell.kind === 'formula' && plain(cell.formula) === plain(want.formula ?? want.text);
  if (!want.text) return cell.kind === 'empty';
  if (typeof cell.value === 'number') return Number(want.text) === cell.value || norm(cell.text) === norm(want.text) || (Number.isNaN(Number(want.text)) && /\d/.test(want.text));
  return norm(String(cell.value ?? '')) === norm(want.text);
}

/** One sentence on what is in the workbook now. It is only ever built from cells that were read back. */
function describe(written, { lang, saved }) {
  const ar = lang === 'ar', all = Object.values(written), bad = all.filter((w) => !w.ok), place = all[0]?.at;
  const list = (items) => items.slice(0, 5).join(ar ? ' و' : ', ');
  if (bad.length) return ar ? `ما ضبطت النتيجة في ${list(bad.map((w) => `${w.now.cell}: ${w.now.text || 'فارغة'}`))}.` : `The result is not right in ${list(bad.map((w) => `${w.now.cell}: ${w.now.text || 'empty'}`))}.`;
  const values = all.filter((w) => w.now.kind !== 'formula').map((w) => (ar ? `${w.now.text || 'فراغ'} في ${w.now.cell}` : `${w.now.text || 'nothing'} in ${w.now.cell}`));
  const formulas = all.filter((w) => w.now.kind === 'formula').map((w) => (ar ? `${w.now.cell} طلعت ${w.now.text}` : `${w.now.cell} gives ${w.now.text}`));
  const where = ar ? `في ورقة ${place.sheet} من ملف ${place.book}` : `in sheet ${place.sheet} of ${place.book}`;
  return [values.length ? (ar ? `كتبت ${list(values)}، ${where}` : `Entered ${list(values)}, ${where}`) : where, formulas.length ? (ar ? `والمعادلة في ${list(formulas)}` : `the formula in ${list(formulas)}`) : '', saved ? (ar ? 'وحفظت الملف' : 'and the file is saved') : ''].filter(Boolean).join(ar ? '، ' : ', ') + '.';
}

/** Carries out the Excel part of a taught method. One per run. */
class Sheet {
  constructor({ agent, version, request, signal, state }) {
    Object.assign(this, { agent, request, signal, state, steps: version.steps, shift: shiftOf(version.steps, request) });
    this.state.written ||= {};
  }
  call(cmd, args) { return this.agent.host.call(cmd, args, { signal: this.signal }); }
  books() { return this.call('excel-books', {}); }
  /** Finds the taught workbook, opening it if it is closed. Another workbook is never used in its place. */
  async locate(step) {
    let at = destination(step, await this.books(), this.request);
    if (!at) {
      const from = home(step);
      let file = from.path && fs.existsSync(from.path) ? from.path : null;
      if (!file && from.book) {
        const found = (await this.agent.findFile(from.book, this.signal)).filter((f) => stem(path.basename(f)) === stem(from.book) && /\.xls\w?$/i.test(f) && !path.basename(f).startsWith('~$'));
        if (found.length > 1) throw fail('workbook_ambiguous', found.join(' | '));
        file = found[0];
      }
      if (!file) throw fail('workbook_not_open', from.book || '');
      await this.agent.perform({ type: 'open_file', path: file }, { window: null }, this.signal);
      for (const end = Date.now() + 20000; !at && Date.now() < end;) { at = destination(step, await this.books(), this.request); if (!at) await new Promise((r) => setTimeout(r, 400)); if (this.signal?.aborted) throw fail('cancelled'); }
      if (!at) throw fail('workbook_not_open', from.book);
    }
    this.at = at;
    return at;
  }
  /** Shortcuts go to the front window, so it has to be this workbook and not another one of Excel's. */
  async front() {
    const { window } = await this.call('observe', { bare: 1 });
    if (this.at && window?.window !== this.at.window && (!window || !/^excel$/i.test(window.process) || (await this.books()).some((b) => b.window === window.window))) await this.call('focus', { window: this.at.window });
    return this.call('observe', { bare: 1 });
  }
  async run(step, wanted) {
    const at = await this.locate(step), cell = moved(step.target.name, this.shift);
    if (/(?:^|[A-Z:,])(?:0|-\d+)(?=\D|$)/.test(cell)) throw fail('cell_refused', cell);
    await this.front();
    if (step.action === 'click') {
      await this.call('excel-select', { ...at, cell });
      if (step.button === 'right') await this.call('key', { window: at.window, keys: 'shift+f10' });
    } else {
      const want = entry(step, wanted);
      const now = await this.call('excel-write', { ...at, cell, ...want, ...(this.shift && want.kind === 'formula' && { from: step.target.name }) });
      if (want.kind === 'formula') want.formula = this.shift ? now.formula : want.text;
      this.state.written[`${at.path}|${at.sheet}|${cell}`] = { at, want, now, step: step.id };
    }
    return at.adapted || this.shift ? 'adapted' : 'same';
  }
  async saved() {
    for (const end = Date.now() + 4000; ; await new Promise((r) => setTimeout(r, 250))) {
      const ok = (await this.books()).find((b) => b.path === this.at.path)?.saved === true;
      if (ok || Date.now() > end) return ok;
    }
  }
  /** Reads every written cell again at the end, when all formulas have their final inputs. */
  async verify(lang, saved) {
    const { written } = this.state, all = Object.values(written);
    for (const w of all) { [w.now] = await this.call('excel-read', { ...w.at, cells: [w.now.cell] }); w.ok = holds(w.now, w.want); }
    return { checks: all.map((w) => ({ step: w.step, cell: w.now.cell, sheet: w.at.sheet, book: w.at.book, formula: w.now.kind === 'formula' ? w.now.formula : undefined, value: w.now.value, ok: w.ok })), message: all.length ? describe(written, { lang, saved }) : null };
  }
}
module.exports = { Sheet, withoutPlace, isCell, isExcel, isFormula, references, destination, shiftOf, moved, amount, entry, holds, describe };
