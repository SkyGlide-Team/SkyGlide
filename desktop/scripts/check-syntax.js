'use strict';
// Parses every source file and checks that UI strings used in code exist in both languages.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.join(__dirname, '..');
const files = [];
(function walk(dir) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p); else if (p.endsWith('.js')) files.push(p);
  }
})(path.join(root, 'src'));
for (const d of ['tests/unit', 'tests/e2e']) for (const f of fs.readdirSync(path.join(root, d))) if (f.endsWith('.js')) files.push(path.join(root, d, f));

let bad = 0;
const fail = (m) => { bad++; console.error(m); };
for (const f of files) {
  try { new vm.Script(`(async function(){${fs.readFileSync(f, 'utf8')}\n})`, { filename: f }); } catch (e) { fail(`${f}: ${e.message}`); }
}
const strings = vm.runInNewContext(`${fs.readFileSync(path.join(root, 'src/renderer/i18n.js'), 'utf8')};I18N`);
for (const [k, v] of Object.entries(strings)) if (!Array.isArray(v) || v.length !== 2 || !v[0] || !v[1]) fail(`i18n: ${k} is incomplete`);
for (const f of ['ui.js', 'app.js', 'overlay.js']) {
  const text = fs.readFileSync(path.join(root, 'src/renderer', f), 'utf8');
  for (const m of text.matchAll(/\bt\('([\w.-]+)'\)/g)) if (!strings[m[1]]) fail(`i18n: ${f} uses missing key ${m[1]}`);
}
console.log(`${files.length} files checked, ${bad} problems`);
process.exit(bad ? 1 : 0);
