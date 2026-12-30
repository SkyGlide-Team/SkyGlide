'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const ExcelJS = require('exceljs');
const { ExcelAdapter, learnExcelMethod, readRules, ensureSamples, parseRange, STYLES } = require('../../src/adapters/excel');

async function setup() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-x-'));
  await ensureSamples(dir);
  return { dir, adapter: new ExcelAdapter({ workbooksDir: dir, outputDir: path.join(dir, 'out'), engine: () => 'exceljs' }) };
}
async function addRule(file, ref, threshold, style, operator = 'greaterThan') {
  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(file);
  wb.worksheets[0].addConditionalFormatting({ ref, rules: [{ type: 'cellIs', operator, formulae: [threshold], priority: 1, style: { fill: { type: 'pattern', pattern: 'solid', bgColor: { argb: STYLES[style] } } } }] });
  await wb.xlsx.writeFile(file);
}

test('learns range, threshold and style from the rule added between two saved files', async () => {
  const { dir } = await setup();
  const file = path.join(dir, 'Expenses.xlsx');
  const before = await readRules(file);
  await addRule(file, 'B3:B11', 500, 'light-red');
  const c = learnExcelMethod({ before, after: await readRules(file) });
  assert.deepEqual(c.issues, []);
  const ex = Object.fromEntries(c.params.map((p) => [p.name, p.example]));
  assert.equal(ex.target_range, 'B3:B11'); assert.equal(ex.threshold, 500); assert.equal(ex.highlight_style, 'light-red');
  assert.deepEqual(learnExcelMethod({ before, after: before }).issues, ['no_effect']);
});

test('a rule the runner cannot replay is refused', async () => {
  const { dir } = await setup();
  const file = path.join(dir, 'Expenses.xlsx');
  await addRule(file, 'B3:B11', 500, 'light-red', 'lessThan');
  assert.ok(learnExcelMethod({ before: [], after: await readRules(file) }).issues.includes('unsupported_rule'));
});

for (const args of [
  { workbook: 'January.xlsx', worksheet: 'January', target_range: 'C4:C12', threshold: 1000, highlight_style: 'purple' },
  { workbook: 'February.xlsx', worksheet: 'February', target_range: 'D5:D9', threshold: 750, highlight_style: 'green' }
]) {
  test(`applies and verifies ${args.workbook} without touching the source`, async () => {
    const { dir, adapter } = await setup();
    const source = fs.readFileSync(path.join(dir, args.workbook));
    const { baseline, target } = await adapter.preflight({}, args);
    await adapter.precommit({ target, baseline });
    await adapter.write({ args, target });
    const v = await adapter.verify({ baseline, args, target });
    assert.equal(v.status, 'verified', JSON.stringify(v.observed));
    assert.deepEqual(source, fs.readFileSync(path.join(dir, args.workbook)));
    if (args.workbook === 'January.xlsx') {
      assert.deepEqual(v.observed.matching, ['C4', 'C6', 'C10', 'C12']);
      assert.deepEqual(v.observed.equalExcluded, ['C8']);
    } else { assert.deepEqual(v.observed.matching, ['D5', 'D8']); assert.deepEqual(v.observed.equalExcluded, ['D6']); }
  });
}

test('an altered output is a mismatch', async () => {
  const { adapter } = await setup();
  const args = { workbook: 'January.xlsx', worksheet: 'January', target_range: 'C4:C12', threshold: 1000, highlight_style: 'purple' };
  const { baseline, target } = await adapter.preflight({}, args);
  await adapter.write({ args, target });
  const wb = new ExcelJS.Workbook();
  await wb.xlsx.readFile(target.output);
  wb.worksheets[0].getCell('C5').value = 1;
  await wb.xlsx.writeFile(target.output);
  const v = await adapter.verify({ baseline, args, target });
  assert.equal(v.status, 'mismatch');
  assert.deepEqual(v.observed.changedCells, ['January!C5']);
});

test('bad ranges, formats and files are rejected explicitly', async () => {
  const { dir, adapter } = await setup();
  const args = { workbook: 'January.xlsx', worksheet: 'January', target_range: 'C12:C4', threshold: 1, highlight_style: 'purple' };
  await assert.rejects(adapter.preflight({}, args), { code: 'invalid_range' });
  await assert.rejects(adapter.preflight({}, { ...args, workbook: 'None.xlsx' }), { code: 'workbook_not_found' });
  await assert.rejects(adapter.preflight({}, { ...args, target_range: 'A4:A12' }), { code: 'no_numeric_cells' });
  fs.writeFileSync(path.join(dir, 'old.xls'), 'x');
  await assert.rejects(adapter.preflight({}, { ...args, workbook: 'old.xls' }), { code: 'unsupported_format' });
  assert.equal(parseRange('XFE1:XFE2'), null);
});
