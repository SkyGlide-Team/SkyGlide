'use strict';
// Turns a folder made by scripts/package.js into the files the team downloads.
//   node scripts/make-release.js --build <release folder> --nsis <makensis.exe> [--out <folder>]
// The build is copied, never changed. A folder with settings, user data or key-shaped text is refused.
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const ROOT = path.join(__dirname, '..');
const { version } = require('../package.json');
const arg = (name) => { const i = process.argv.indexOf(`--${name}`); return i > 0 ? path.resolve(process.argv[i + 1]) : null; };
const build = arg('build'), nsis = arg('nsis'), out = arg('out') || path.join(ROOT, 'dist');
if (!build || !fs.existsSync(path.join(build, 'SkyGlide.exe'))) throw new Error('--build must name a folder that holds SkyGlide.exe');

const app = path.join(out, 'SkyGlide');
if (fs.existsSync(app)) throw new Error(`already exists: ${app}`);
// provider-location.txt points at a key file on the computer that made the build.
fs.cpSync(build, app, { recursive: true, filter: (f) => path.basename(f) !== 'provider-location.txt' });
for (const f of ['READ-ME-FIRST.txt', 'Set API Key.cmd', 'api-key-template.txt']) {
  // Notepad and cmd.exe expect Windows line endings.
  fs.writeFileSync(path.join(app, f), fs.readFileSync(path.join(ROOT, 'packaging', f), 'utf8').replace(/\r?\n/g, '\r\n'));
}

const files = fs.readdirSync(app, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.join(e.parentPath, e.name));
const KEY = /AIza[0-9A-Za-z_-]{35}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}/;
const PRIVATE = /^(?:\.env.*|provider-location\.txt|skills\.json|settings\.json|island\.json)$/i;
const own = path.join(app, 'resources', 'app');
const bad = files.filter((f) => (PRIVATE.test(path.basename(f)) && !f.includes('node_modules')) || (f.startsWith(own) || /\.(?:txt|cmd|json)$/i.test(f)) && KEY.test(fs.readFileSync(f, 'latin1')));
if (bad.length) throw new Error(`refused, private content in: ${bad.map((f) => path.relative(app, f)).join(', ')}`);

const zip = path.join(out, 'SkyGlide-Windows-Portable.zip');
const tar = path.join(process.env.SystemRoot, 'System32', 'tar.exe');
execFileSync(tar, ['-a', '-c', '-f', zip, '-C', out, 'SkyGlide'], { timeout: 600000, windowsHide: true });
const listed = execFileSync(tar, ['-t', '-f', zip], { encoding: 'utf8', maxBuffer: 1 << 26 }).split(/\r?\n/).filter((l) => l && !l.endsWith('/')).length;
if (listed !== files.length) throw new Error(`zip holds ${listed} files, the folder holds ${files.length}`);

const made = { zip };
if (nsis) {
  // Only these names are ever removed by an update or the uninstaller.
  const top = fs.readdirSync(app, { withFileTypes: true });
  const list = path.join(out, 'files.nsh');
  fs.writeFileSync(list, `!macro RemoveAppFiles\r\n${top.map((e) => (e.isDirectory() ? `  RMDir /r "$INSTDIR\\${e.name}"` : `  Delete "$INSTDIR\\${e.name}"`)).join('\r\n')}\r\n!macroend\r\n`);
  made.setup = path.join(out, 'SkyGlide-Windows-Setup.exe');
  execFileSync(nsis, ['/V2', `/DAPP=${app}`, `/DOUT=${made.setup}`, `/DFILES=${list}`, `/DVERSION=${version}`, `/DICON=${path.join(ROOT, 'src', 'renderer', 'brand', 'plum.ico')}`, path.join(ROOT, 'packaging', 'installer.nsi')], { timeout: 1200000, windowsHide: true, stdio: 'inherit' });
}
console.log(JSON.stringify({ version, files: files.length, ...made }, null, 2));
