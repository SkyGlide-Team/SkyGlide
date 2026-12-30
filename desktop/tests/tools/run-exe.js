'use strict';
// Runs end-to-end scenarios against the newest built SkyGlide.exe instead of the sources.
//   node tests/tools/run-exe.js brand island ...
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const root = path.join(__dirname, '..', '..');
const release = path.join(root, 'release');
const newest = fs.readdirSync(release, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name).sort().pop();
const exe = path.join(release, newest, 'SkyGlide.exe');
console.log('executable:', exe);
const fixture = path.join(root, '..', 'SkyGlide-Arabic-Voice.wav'); // used by the `voice` scenario
const env = { SKYGLIDE_VOICE_FIXTURE: fixture, ...process.env, SKYGLIDE_E2E_EXE: exe };
const r = spawnSync(process.execPath, [path.join(root, 'tests', 'e2e', 'run.js'), ...process.argv.slice(2)], { stdio: 'inherit', env });
process.exit(r.status ?? 1);
