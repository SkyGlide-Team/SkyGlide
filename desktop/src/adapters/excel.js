'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { fail } = require('./folder-adapter');

const STYLES = { 'light-red': 'FFFFC7CE', purple: 'FFD9C2F0', yellow: 'FFFFEB9C', green: 'FFC6EFCE', blue: 'FFBDD7EE' };

const exceljs = () => require('exceljs');
const colNum = (c) => [...c].reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0);
function parseRange(ref) {
  const m = /^([A-Z]{1,3})(\d{1,7}):([A-Z]{1,3})(\d{1,7})$/.exec(String(ref).replace(/\$/g, '').toUpperCase());
  if (!m) return null;
  const r = { left: colNum(m[1]), top: +m[2], right: colNum(m[3]), bottom: +m[4] };
  if (r.left > r.right || r.top > r.bottom || r.top < 1 || r.bottom > 1048576 || r.right > 16384) return null;
  return (r.right - r.left + 1) * (r.bottom - r.top + 1) > 200000 ? null : r;
}

async function load(file) {
  if (path.extname(file).toLowerCase() !== '.xlsx') throw fail('unsupported_format');
  let bytes;
  try { bytes = await fs.promises.readFile(file); } catch (e) {
    throw fail(e.code === 'ENOENT' ? 'workbook_not_found' : ['EBUSY', 'EPERM', 'EACCES'].includes(e.code) ? 'workbook_locked' : 'workbook_unreadable', e.message);
  }
  const wb = new (exceljs().Workbook)();
  try { await wb.xlsx.load(bytes); } catch (e) { throw fail('workbook_unreadable', e.message); }
  return wb;
}

const fillOf = (rule) => rule.style?.fill?.bgColor?.argb || rule.style?.fill?.fgColor?.argb || null;
function rulesOf(wb) {
  const out = [];
  for (const ws of wb.worksheets) {
    for (const cf of ws.conditionalFormattings || []) {
      for (const r of cf.rules || []) {
        const formulae = (r.formulae || []).map(String);
        out.push({ worksheet: ws.name, range: String(cf.ref).replace(/\$/g, ''), type: r.type, operator: r.operator || null, formulae, fill: fillOf(r) });
      }
    }
  }
  return out;
}
const ruleKey = (r) => JSON.stringify([r.worksheet, r.range, r.type, r.operator, r.formulae, r.fill]);
function minus(a, b) {
  const left = new Map();
  for (const r of b) left.set(ruleKey(r), (left.get(ruleKey(r)) || 0) + 1);
  return a.filter((r) => { const n = left.get(ruleKey(r)) || 0; if (n) left.set(ruleKey(r), n - 1); return !n; });
}

/** Values and formulas only. Cached formula results may legitimately be recalculated. */
function cellMap(wb) {
  const out = {};
  for (const ws of wb.worksheets) {
    ws.eachRow({ includeEmpty: false }, (row) => row.eachCell({ includeEmpty: false }, (cell) => {
      const v = cell.value;
      if (v === null || v === undefined) return;
      out[`${ws.name}!${cell.address}`] = cell.formula ? `=${cell.formula}` : JSON.stringify(v);
    }));
  }
  return out;
}
function cellsInRange(ws, ref) {
  const r = parseRange(ref), cells = [];
  for (let y = r.top; y <= r.bottom; y++) for (let x = r.left; x <= r.right; x++) {
    const cell = ws.getCell(y, x);
    const v = cell.formula ? cell.result : cell.value;
    cells.push({ address: cell.address, value: v ?? null });
  }
  return cells;
}
function summarize(ws, ref, threshold) {
  const cells = cellsInRange(ws, ref);
  const numeric = cells.filter((c) => typeof c.value === 'number');
  return {
    numeric: numeric.length,
    matching: numeric.filter((c) => c.value > threshold).map((c) => c.address),
    equal: numeric.filter((c) => c.value === threshold).map((c) => c.address),
    // Excel ranks text above every number, so text cells would also be highlighted.
    nonNumeric: cells.filter((c) => c.value !== null && typeof c.value !== 'number').map((c) => c.address)
  };
}

function styleName(argb) {
  const hit = Object.entries(STYLES).find(([, v]) => v === String(argb || '').toUpperCase());
  return hit ? hit[0] : argb;
}

/** Learn from the rule the user actually added between the two saved states. */
function learnExcelMethod({ before, after }) {
  const added = minus(after, before);
  const issues = [];
  if (!added.length) issues.push('no_effect');
  if (added.length > 1) issues.push('multiple_effects');
  const r = added.length === 1 ? added[0] : null;
  const threshold = r ? Number(r.formulae[0]) : NaN;
  if (r && (r.type !== 'cellIs' || r.operator !== 'greaterThan' || !Number.isFinite(threshold) || !r.fill || !parseRange(r.range))) issues.push('unsupported_rule');
  const p = (name, type, example) => ({ name, type, required: true, example, provenance: 'observed' });
  return {
    goal: 'highlight_greater_than', app: 'excel', issues, steps: [], scope: null,
    rule: r ? { type: r.type, operator: r.operator, provenance: 'observed' } : null,
    effect: r ? { type: 'conditional_format_added', observed: r } : null,
    params: r ? [p('workbook', 'file', null), p('worksheet', 'string', r.worksheet), p('target_range', 'range', r.range),
      p('threshold', 'number', threshold), p('highlight_style', 'color', styleName(r.fill))] : []
  };
}

class ExcelAdapter {
  goal = 'highlight_greater_than';
  app = 'excel';
  /** @param {{workbooksDir:string,outputDir:string,engine:()=>string}} o */
  constructor(o) { Object.assign(this, o); this.attached = new Map(); }
  isOpen() { return true; }
  attach(file) { this.attached.set(path.basename(file).toLowerCase(), file); return path.basename(file); }
  resolveWorkbook(name) {
    const base = path.basename(String(name));
    const file = this.attached.get(base.toLowerCase()) || path.join(this.workbooksDir, base);
    if (!fs.existsSync(file)) throw fail('workbook_not_found');
    return file;
  }

  /** Values still needed, in the order they should be asked for. */
  async missing(args) {
    if (!args.workbook) return { slot: 'workbook' };
    if (!args.worksheet) {
      const wb = await load(this.resolveWorkbook(args.workbook));
      if (wb.worksheets.length === 1) args.worksheet = wb.worksheets[0].name;
      else return { slot: 'worksheet', options: wb.worksheets.map((w) => w.name) };
    }
    return ['target_range', 'threshold', 'highlight_style'].filter((s) => args[s] === undefined).map((slot) => ({ slot }))[0] || null;
  }

  async preflight(version, args) {
    const file = this.resolveWorkbook(args.workbook);
    const bytes = await fs.promises.readFile(file).catch(() => { throw fail('workbook_locked'); });
    const wb = await load(file);
    const ws = wb.getWorksheet(args.worksheet);
    if (!ws) throw fail('worksheet_not_found');
    if (!parseRange(args.target_range)) throw fail('invalid_range');
    if (!Number.isFinite(args.threshold)) throw fail('invalid_threshold');
    if (!STYLES[args.highlight_style]) throw fail('invalid_style');
    const summary = summarize(ws, args.target_range, args.threshold);
    if (!summary.numeric) throw fail('no_numeric_cells');
    const ext = path.extname(file);
    let output, n = 0;
    do { output = path.join(this.outputDir, `${path.basename(file, ext)} - SkyGlide${n ? ` ${n + 1}` : ''}${ext}`); n++; } while (fs.existsSync(output));
    return {
      baseline: { rules: rulesOf(wb), cells: cellMap(wb), hash: hash(bytes) },
      target: { source: file, output, engine: this.engine(), summary }, duplicates: 0
    };
  }

  async prepare() {}
  async precommit({ target, baseline }) {
    if (hash(await fs.promises.readFile(target.source)) !== baseline.hash) throw fail('target_changed');
    if (fs.existsSync(target.output)) throw fail('target_changed');
  }

  /** The single write: a new output file. The source workbook is never modified. */
  async write({ args, target }) {
    await fs.promises.mkdir(this.outputDir, { recursive: true });
    if (target.engine === 'excel') return this.writeWithExcel(args, target);
    const wb = await load(target.source);
    const ws = wb.getWorksheet(args.worksheet);
    const priorities = ws.conditionalFormattings.flatMap((c) => c.rules.map((r) => r.priority || 0));
    ws.addConditionalFormatting({
      ref: args.target_range,
      rules: [{
        type: 'cellIs', operator: 'greaterThan', formulae: [args.threshold], priority: Math.max(0, ...priorities) + 1,
        style: { fill: { type: 'pattern', pattern: 'solid', bgColor: { argb: STYLES[args.highlight_style] } } }
      }]
    });
    await wb.xlsx.writeFile(target.output);
  }

  async writeWithExcel(args, target) {
    await fs.promises.copyFile(target.source, target.output, fs.constants.COPYFILE_EXCL);
    const argb = STYLES[args.highlight_style];
    const [r, g, b] = [2, 4, 6].map((i) => parseInt(argb.slice(i, i + 2), 16));
    const request = `${target.output}.request.json`;
    await fs.promises.writeFile(request, JSON.stringify({
      file: target.output, worksheet: args.worksheet, range: args.target_range, threshold: args.threshold, color: r + g * 256 + b * 65536
    }));
    // In a packaged build the script lives outside the asar archive.
    const script = path.join(__dirname, 'excel-native.ps1').replace('app.asar' + path.sep, 'app.asar.unpacked' + path.sep);
    try {
      await new Promise((resolve, reject) => {
        const p = spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script, '-Request', request], { windowsHide: true });
        let err = '';
        const timer = setTimeout(() => { p.kill(); reject(fail('target_timeout')); }, 60000);
        p.stderr.on('data', (d) => { err += d; });
        p.on('error', (e) => { clearTimeout(timer); reject(fail('excel_unavailable', e.message)); });
        p.on('close', (code) => { clearTimeout(timer); code === 0 ? resolve() : reject(fail('excel_failed', err.slice(0, 500))); });
      });
    } finally { await fs.promises.rm(request, { force: true }); }
  }

  async verify({ baseline, args, target }) {
    const expected = { worksheet: args.worksheet, range: args.target_range, type: 'cellIs', operator: 'greaterThan', threshold: args.threshold, fill: STYLES[args.highlight_style] };
    const base = {
      app: this.app, checkedAt: new Date().toISOString(), expected, output: target.output,
      path: target.engine === 'excel' ? 'Desktop Excel wrote the rule; ExcelJS reopened the file' : 'File workflow: ExcelJS wrote a copy, then reopened it'
    };
    if (!fs.existsSync(target.output)) return { ...base, status: 'no_effect', observed: { rules: [] } };
    let wb;
    try { wb = await load(target.output); } catch (e) { return { ...base, status: 'uncertain', observed: { error: e.message } }; }
    const rules = rulesOf(wb);
    const added = minus(rules, baseline.rules), removed = minus(baseline.rules, rules);
    const now = cellMap(wb);
    const changed = [...new Set([...Object.keys(now), ...Object.keys(baseline.cells)])].filter((k) => now[k] !== baseline.cells[k]);
    const r = added[0];
    const ruleOk = added.length === 1 && r.worksheet === expected.worksheet && r.range === expected.range && r.type === 'cellIs' &&
      r.operator === 'greaterThan' && Number(r.formulae[0]) === expected.threshold && String(r.fill).toUpperCase() === expected.fill;
    const ws = wb.getWorksheet(args.worksheet);
    const cells = ws ? summarize(ws, args.target_range, args.threshold) : null;
    const sourceIntact = fs.existsSync(target.source) && hash(fs.readFileSync(target.source)) === baseline.hash;
    const ok = ruleOk && !removed.length && !changed.length && sourceIntact;
    return {
      ...base, status: ok ? 'verified' : added.length || changed.length || removed.length ? 'mismatch' : 'no_effect',
      observed: { rules: added, removedRules: removed.length, changedCells: changed.slice(0, 20), matching: cells?.matching, equalExcluded: cells?.equal, sourceIntact }
    };
  }
}

const hash = (b) => require('node:crypto').createHash('sha256').update(b).digest('hex');
const readRules = async (file) => rulesOf(await load(file));

/** Synthetic data only, created when no sample workbook is present. */
async function ensureSamples(dir) {
  await fs.promises.mkdir(dir, { recursive: true });
  const make = async (name, sheet, col, first, rows) => {
    const file = path.join(dir, name);
    if (fs.existsSync(file)) return;
    const wb = new (exceljs().Workbook)();
    const ws = wb.addWorksheet(sheet);
    ws.getCell('A1').value = sheet;
    ws.getCell(`A${first - 1}`).value = 'Item';
    ws.getCell(`${col}${first - 1}`).value = 'Amount';
    rows.forEach(([label, amount], i) => { ws.getCell(`A${first + i}`).value = label; ws.getCell(`${col}${first + i}`).value = amount; });
    const last = first + rows.length;
    ws.getCell(`A${last}`).value = 'Total';
    ws.getCell(`${col}${last}`).value = { formula: `SUM(${col}${first}:${col}${last - 1})`, result: rows.reduce((n, r) => n + r[1], 0) };
    ws.getColumn('A').width = 22;
    await wb.xlsx.writeFile(file);
  };
  await make('Expenses.xlsx', 'December', 'B', 3, [['Rent', 1800], ['Groceries', 640], ['Coffee', 85], ['Internet', 299], ['Fuel', 500], ['Books', 120], ['Repairs', 730], ['Gifts', 260], ['Phone', 190]]);
  await make('January.xlsx', 'January', 'C', 4, [['Rent', 1800], ['Groceries', 940], ['Laptop', 3200], ['Internet', 299], ['Insurance', 1000], ['Books', 120], ['Repairs', 1001], ['Gifts', 260], ['Travel', 1450]]);
  await make('February.xlsx', 'February', 'D', 5, [['Rent', 1800], ['Groceries', 750], ['Fuel', 420], ['Course', 751], ['Phone', 190]]);
}

module.exports = { ExcelAdapter, learnExcelMethod, readRules, parseRange, ensureSamples, STYLES };
