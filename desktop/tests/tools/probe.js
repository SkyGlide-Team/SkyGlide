'use strict';
// Read-only environment probe: which speech voices and earlier audio fixtures exist.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const found = [];
(function walk(dir, depth) {
  let entries = [];
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    const p = path.join(dir, e.name);
    if (e.isDirectory() && depth < 2 && (depth > 0 || /skyglide|codex|voice|fixture/i.test(e.name))) walk(p, depth + 1);
    else if (/\.wav$/i.test(e.name)) found.push(p);
  }
})(os.tmpdir(), 0);
(function walk(dir, depth) {
  let entries = [];
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
  for (const e of entries) {
    if (e.name === 'node_modules' || e.name === '.git') continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory() && depth < 3) walk(p, depth + 1); else if (/\.wav$/i.test(e.name)) found.push(p);
  }
})(path.resolve(__dirname, '..', '..', '..'), 0);
console.log('wav files:', found.slice(0, 30));
console.log(execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
  "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Culture.Name + ' ' + $_.VoiceInfo.Name }; Get-ChildItem 'HKLM:\\SOFTWARE\\Microsoft\\Speech_OneCore\\Voices\\Tokens' | ForEach-Object { 'onecore ' + $_.PSChildName }; Get-Process WINWORD,mspaint -ErrorAction SilentlyContinue | ForEach-Object { 'running ' + $_.ProcessName + ' ' + $_.MainWindowTitle }; Get-CimInstance Win32_Process -Filter \"name='electron.exe' or name='SkyGlide.exe'\" | ForEach-Object { 'proc ' + $_.ProcessId + ' ' + $_.Name + ' ' + $_.ExecutablePath }"], { encoding: 'utf8' }));
