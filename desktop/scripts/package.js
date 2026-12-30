'use strict';
// Builds a portable Windows folder: Electron's runtime renamed to SkyGlide.exe, the app sources and
// only the production dependencies. No settings file or key is ever copied.
//   node scripts/package.js [--provider <existing provider settings file>] [--zip]
// --provider writes provider-location.txt (a path, not its contents) beside the exe for this computer.
// The zip is made before that file, so it can be given to someone else.
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const ROOT = path.join(__dirname, '..');
const pkg = require('../package.json');
const args = process.argv.slice(2);
const at = args.indexOf('--provider');
const provider = at >= 0 ? path.resolve(args[at + 1] || '') : null;
if (provider && !fs.existsSync(provider)) throw new Error('--provider file does not exist');

const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15);
const release = path.join(ROOT, 'release', `SkyGlide-${pkg.version}-win32-x64-${stamp}`);
if (fs.existsSync(release)) throw new Error(`already exists: ${release}`);
const app = path.join(release, 'resources', 'app');

const copy = (from, to, filter) => fs.cpSync(from, to, { recursive: true, dereference: true, filter });

// 1. Runtime
copy(path.dirname(require('electron')), release);
fs.renameSync(path.join(release, 'electron.exe'), path.join(release, 'SkyGlide.exe'));
fs.rmSync(path.join(release, 'resources', 'default_app.asar'), { force: true });
// The project's own icon, so Explorer and the taskbar do not show Electron's.
execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, 'set-icon.ps1'),
  '-Exe', path.join(release, 'SkyGlide.exe'), '-Icon', path.join(ROOT, 'src', 'renderer', 'brand', 'plum.ico')], { timeout: 180000, windowsHide: true });

// 2. Application. Unpacked on purpose: PowerShell has to read the .ps1 files from disk.
copy(path.join(ROOT, 'src'), path.join(app, 'src'), (f) => !path.basename(f).startsWith('.env'));
const { name, productName, version, description, main, dependencies } = pkg;
fs.writeFileSync(path.join(app, 'package.json'), JSON.stringify({ name, productName, version, description, main, dependencies }, null, 2));

// 3. Production dependencies, laid out the way Node resolves them (pnpm keeps them behind links).
function locate(dep, from) {
  for (let dir = from; ; dir = path.dirname(dir)) {
    const found = path.join(dir, 'node_modules', dep);
    if (fs.existsSync(path.join(found, 'package.json'))) return fs.realpathSync(found);
    if (dir === path.dirname(dir)) return null;
  }
}
const packages = [];
function install(dep, from, parent, optional) {
  const source = locate(dep, from);
  if (!source) { if (optional) return; throw new Error(`missing dependency ${dep}; run the install first`); }
  const manifest = JSON.parse(fs.readFileSync(path.join(source, 'package.json'), 'utf8'));
  // Where would the copy made so far resolve it? Reuse the same version, otherwise nest under the parent.
  const seen = locateCopied(dep, parent);
  if (seen && seen.version === manifest.version) return;
  const target = path.join(seen ? parent : app, 'node_modules', dep);
  copy(source, target, (f) => path.relative(source, f).split(path.sep)[0] !== 'node_modules');
  packages.push(`${dep}@${manifest.version}`);
  for (const d of Object.keys(manifest.dependencies || {})) install(d, source, target, false);
  for (const d of Object.keys(manifest.optionalDependencies || {})) install(d, source, target, true);
}
function locateCopied(dep, from) {
  for (let dir = from; dir.startsWith(app); dir = path.dirname(dir)) {
    const file = path.join(dir, 'node_modules', dep, 'package.json');
    if (fs.existsSync(file)) return JSON.parse(fs.readFileSync(file, 'utf8'));
  }
  return null;
}
for (const dep of Object.keys(dependencies)) install(dep, ROOT, app, false);

// 4. Refuse to hand out a folder that holds a settings file.
const files = fs.readdirSync(release, { recursive: true }).map(String);
const secrets = files.filter((f) => /^\.env(\.|$)/i.test(path.basename(f)));
if (secrets.length) throw new Error(`settings files must not ship: ${secrets.join(', ')}`);

let zip = null;
if (args.includes('--zip')) {
  zip = `${release}.zip`;
  // Windows' own tar: it handles the long dependency paths that Compress-Archive drops.
  const tar = path.join(process.env.SystemRoot, 'System32', 'tar.exe');
  execFileSync(tar, ['-a', '-c', '-f', zip, '-C', path.dirname(release), path.basename(release)], { timeout: 600000, windowsHide: true });
  const listed = execFileSync(tar, ['-t', '-f', zip], { encoding: 'utf8', maxBuffer: 1 << 26 }).split(/\r?\n/).filter((l) => l && !l.endsWith('/')).length;
  const expected = fs.readdirSync(release, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).length;
  if (listed !== expected) throw new Error(`zip holds ${listed} files, the folder holds ${expected}`);
}
if (provider) fs.writeFileSync(path.join(release, 'provider-location.txt'), `${provider}\n`);

console.log(JSON.stringify({ exe: path.join(release, 'SkyGlide.exe'), zip, packages: packages.length, providerPointer: !!provider }, null, 2));
