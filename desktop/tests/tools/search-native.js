'use strict';
// Runs both searches for real: a throwaway Chrome profile and a synthetic folder. Closes only
// the windows it opened. Optional argument: a built app folder (…/resources/app) to load from.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = path.resolve(process.argv[2] || path.join(__dirname, '..', '..'));
const { createDesktop } = require(path.join(root, 'src', 'direct', 'desktop'));
const out = path.join(__dirname, '..', '..', 'artifacts', 'search-native');
fs.mkdirSync(out, { recursive: true });
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'skyglide-search-'));
const fixtures = path.join(temp, 'fixture-documents');
fs.mkdirSync(fixtures);
fs.writeFileSync(path.join(fixtures, 'تقرير الاختبار.txt'), 'synthetic test file');
const ps = (args) => execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, '..', 'e2e', 'fixtures', 'window.ps1'), ...args], { encoding: 'utf8', timeout: 40000 }).trim();
const windows = () => ['chrome', 'explorer'].flatMap((n) => JSON.parse(ps(['-Handles', n]) || '[]'));

(async () => {
  const d = createDesktop({ outputDir: path.join(temp, 'out'), searchRoots: [fixtures], chromeProfile: path.join(temp, 'chrome') });
  const before = windows();
  const report = { loadedFrom: root, runs: [] };
  try {
    for (const [said, shot, title] of [['افتحي كروم وابحثي عن رؤية السعودية 2030', 'chrome.png', 'رؤية السعودية 2030'], ['ابحثي في جهازي عن ملف تقرير الاختبار', 'explorer.png', 'fixture-documents']]) {
      const plan = await d.plan(said);
      const result = await d.run(plan);
      let window = null;
      await new Promise((r) => setTimeout(r, 2500));
      try { window = JSON.parse(ps(['-Contains', title, '-Out', path.join(out, shot)])); } catch (e) { window = { error: e.message.split('\n')[0] }; }
      report.runs.push({ said, kind: plan.kind, query: plan.query, result, window });
    }
  } finally {
    for (const h of windows().filter((w) => !before.includes(w))) ps(['-Close', h]);
    fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  }
})();
