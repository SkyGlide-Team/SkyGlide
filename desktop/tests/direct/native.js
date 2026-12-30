'use strict';
// Real Windows check: opens Word, Paint, Notepad and Calculator and leaves them open.
// Uses synthetic text only and no provider. Run: node tests/direct/native.js [word|paint|notepad|apps]
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createDesktop } = require('../../src/direct/desktop');

const CASES = {
  word: 'افتحي ورد واكتبي قصيدة',
  paint: 'افتحي الرسام وارسمي قلب',
  notepad: 'open notepad and write: SkyGlide synthetic check ٢٠٢٧',
  apps: 'افتح الحاسبة'
};

(async () => {
  const wanted = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(CASES);
  const dir = path.resolve(__dirname, '..', '..', 'artifacts', 'direct', new Date().toISOString().replace(/[:.]/g, '-'));
  fs.mkdirSync(dir, { recursive: true });
  const desktop = createDesktop({ outputDir: dir });
  const report = { os: `${os.version()} ${os.release()}`, cases: [] };
  for (const name of wanted) {
    const entry = { name, request: CASES[name], steps: [] };
    report.cases.push(entry);
    try {
      const plan = await desktop.plan(CASES[name]);
      entry.plan = plan;
      entry.result = await desktop.run(plan, { onStep: (s) => entry.steps.push(s) });
    } catch (e) { entry.result = { status: 'blocked', code: e.code, detail: e.message, candidates: e.candidates }; }
    console.log(`${name}: ${entry.result.status} - ${entry.result.detail}`);
  }
  fs.writeFileSync(path.join(dir, 'report.json'), JSON.stringify(report, null, 2));
  console.log(`evidence: ${dir}`);
  process.exit(report.cases.every((c) => c.result.status === 'verified') ? 0 : 1);
})();
