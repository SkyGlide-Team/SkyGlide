'use strict';
// Looks through the newest build for settings files and key-shaped strings (prints counts and
// file names only), and saves the icon Windows shows for SkyGlide.exe.
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const release = path.join(__dirname, '..', '..', 'release');
const build = path.join(release, fs.readdirSync(release, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name).sort().pop());
const files = fs.readdirSync(build, { recursive: true, withFileTypes: true }).filter((e) => e.isFile()).map((e) => path.join(e.parentPath, e.name));
const settings = files.filter((f) => /^\.env(\.|$)/i.test(path.basename(f)));
const keyShape = /AIza[0-9A-Za-z_-]{35}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}/;
const appFiles = files.filter((f) => f.startsWith(path.join(build, 'resources')) || /\.(txt|json|ini|cfg)$/i.test(f));
const keys = appFiles.filter((f) => keyShape.test(fs.readFileSync(f, 'latin1')));
console.log({ build, files: files.length, settingsFiles: settings.length, keyShapedStringsIn: keys.map((f) => path.relative(build, f)) });

const out = path.join(__dirname, '..', '..', 'artifacts', 'exe-icon.png');
execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
  "Add-Type -AssemblyName System.Drawing; [System.Drawing.Icon]::ExtractAssociatedIcon($env:SG_EXE).ToBitmap().Save($env:SG_PNG)"],
{ env: { ...process.env, SG_EXE: path.join(build, 'SkyGlide.exe'), SG_PNG: out }, windowsHide: true });
console.log('icon saved:', out);
