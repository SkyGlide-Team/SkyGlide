'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const ExcelJS = require('exceljs');
const { ROOT } = require('./harness');

/** engine 'exceljs': file workflow. engine 'excel': the demo rule and every output are written by desktop Excel. */
module.exports = async (s, engine) => {
  const native = engine === 'excel';
  s.report.path = native ? 'desktop Excel through COM, scripted demonstrator' : 'file workflow, scripted demonstrator';
  await s.launch();
  await s.workspace.getByTestId('onboard-start').click();
  await s.workspace.getByTestId('page-home').waitFor();
  await s.invoke('settings:set', { excelEngine: engine, holdMs: 300 });

  const addRule = async (rec) => {
    if (native) {
      const request = path.join(s.dataDir, 'demo.json');
      fs.writeFileSync(request, JSON.stringify({ file: rec.file, worksheet: 'December', range: 'B3:B11', threshold: 500, color: 0xFF + 0xC7 * 256 + 0xCE * 65536 }));
      execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(ROOT, 'src', 'adapters', 'excel-native.ps1'), '-Request', request], { timeout: 90000 });
      return;
    }
    const wb = new ExcelJS.Workbook();
    await wb.xlsx.readFile(rec.file);
    wb.getWorksheet('December').addConditionalFormatting({ ref: 'B3:B11', rules: [{ type: 'cellIs', operator: 'greaterThan', formulae: [500], priority: 1, style: { fill: { type: 'pattern', pattern: 'solid', bgColor: { argb: 'FFFFC7CE' } } } }] });
    await wb.xlsx.writeFile(rec.file);
  };
  const { version } = await s.teach('excel', addRule, { name: 'تمييز المصاريف', before: () => s.workspace.getByTestId('teach-workbook').selectOption('Expenses.xlsx') });
  const ex = Object.fromEntries(version.params.map((p) => [p.name, p.example]));
  assert.deepEqual([ex.target_range, ex.threshold, ex.highlight_style], ['B3:B11', 500, 'light-red']);
  s.check('Learned the rule from the saved workbook difference', { rule: version.rule, params: version.params });

  await s.restart();
  const cases = [
    { say: 'ميّز المصاريف في January.xlsx بالنطاق C4:C12 أكبر من 1000 باللون البنفسجي', sheet: 'January', range: 'C4:C12', threshold: 1000, fill: 'FFD9C2F0', matching: ['C4', 'C6', 'C10', 'C12'], equal: ['C8'] },
    { say: 'highlight cells D5:D9 greater than 750 in green in February.xlsx', sheet: 'February', range: 'D5:D9', threshold: 750, fill: 'FFC6EFCE', matching: ['D5', 'D8'], equal: ['D6'] }
  ];
  for (const c of cases) {
    const source = path.join(s.data, 'workbooks', `${c.sheet}.xlsx`), original = fs.readFileSync(source);
    await s.say(c.say);
    const plan = await s.task('approval');
    assert.deepEqual(plan.plan.target.summary.matching, c.matching);
    assert.equal(fs.existsSync(plan.plan.target.output), false);
    await s.shot(`${c.sheet}-approval`);
    await s.overlay.getByTestId('approve').click();
    const t = await s.task('verified', 90000);
    assert.equal(plan.plan.target.engine, engine);
    // Read the output here as well, without the app's own verifier.
    const wb = new ExcelJS.Workbook();
    await wb.xlsx.readFile(t.verification.output);
    const cf = wb.getWorksheet(c.sheet).conditionalFormattings;
    assert.equal(cf.length, 1);
    assert.equal(cf[0].ref, c.range);
    assert.deepEqual([cf[0].rules[0].type, cf[0].rules[0].operator, Number(cf[0].rules[0].formulae[0]), cf[0].rules[0].style.fill.bgColor.argb], ['cellIs', 'greaterThan', c.threshold, c.fill]);
    assert.deepEqual(t.verification.observed.equalExcluded, c.equal);
    assert.deepEqual(fs.readFileSync(source), original);
    fs.copyFileSync(t.verification.output, path.join(s.out, path.basename(t.verification.output)));
    await s.shot(`${c.sheet}-verified`);
    s.check(`${c.sheet}: ${c.range} > ${c.threshold} applied and verified, equal value excluded`, t.verification);
  }
};
