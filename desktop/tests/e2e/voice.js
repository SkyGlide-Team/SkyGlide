'use strict';
// A synthesized Saudi Arabic clip is played into Chromium's virtual microphone. The app
// records it, the configured Gemini provider transcribes it, and real Chrome is changed.
// Nothing is mocked. This script never reads the provider configuration.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { demonstrator } = require('./chrome');
const { until, sleep, freePort } = require('./harness');

const NAME = 'مصادر الصوت'; // the clip says: أنشئ مجلد في المفضلة باسم مصادر الصوت

function wavSeconds(file) {
  const b = fs.readFileSync(file);
  assert.equal(b.toString('ascii', 0, 4) + b.toString('ascii', 8, 12), 'RIFFWAVE', 'fixture is not a WAV file');
  let rate = 0;
  for (let at = 12; at + 8 <= b.length;) {
    const id = b.toString('ascii', at, at + 4), size = b.readUInt32LE(at + 4);
    if (id === 'fmt ') rate = b.readUInt32LE(at + 16);
    if (id === 'data') { assert.ok(rate, 'WAV without a format chunk'); return Math.min(size, b.length - at - 8) / rate; }
    at += 8 + size + (size % 2);
  }
  throw new Error('WAV without audio data');
}

module.exports = async (s) => {
  const fixture = path.resolve(process.env.SKYGLIDE_VOICE_FIXTURE || '');
  assert.ok(process.env.SKYGLIDE_VOICE_FIXTURE && fs.existsSync(fixture), 'set SKYGLIDE_VOICE_FIXTURE to the WAV file');
  const seconds = wavSeconds(fixture);
  s.quiet = true;
  s.switches = ['--use-fake-device-for-media-stream', `--use-file-for-fake-audio-capture=${fixture}%noloop`];
  const port = await freePort();
  s.env.SKYGLIDE_E2E_CDP_PORT = String(port);
  s.report.path = 'synthesized WAV through a virtual microphone, real Gemini transcription, real Chrome in a temporary profile';
  s.report.clipSeconds = Number(seconds.toFixed(2));

  const file = () => JSON.parse(fs.readFileSync(path.join(s.data, 'chrome-profile', 'Default', 'Bookmarks'), 'utf8')).roots;
  const barFolders = () => file().bookmark_bar.children.filter((c) => c.type === 'folder').map((c) => c.name);
  const everywhere = (node, name) => (node?.type === 'folder' ? (node.name === name ? 1 : 0) + node.children.reduce((n, c) => n + everywhere(c, name), 0) : 0);

  await s.launch();
  const provider = (await s.state()).provider;
  assert.equal(provider.configured, 'gemini', 'the app reports that Gemini is not configured');
  s.report.provider = { configured: provider.configured, model: provider.model };
  await s.workspace.getByTestId('onboard-start').click();
  await s.workspace.getByTestId('page-home').waitFor();

  let u;
  const taught = await s.teach('chrome-bookmarks', async () => {
    u = await demonstrator(port);
    s.report.chrome = u.version;
    await u.demonstrate('مثال الشرح');
    await until('effect to be observed', async () => (await s.state()).recording.effect, 10000);
  }, { name: 'مجلد في المفضلة' });
  await until('demonstrated folder on disk', () => barFolders().includes('مثال الشرح'), 20000);
  s.check('Fresh Chrome method taught and reviewed', { route: taught.version.route });

  const overlay = s.overlay, mic = overlay.getByTestId('mic'), status = overlay.getByTestId('voice-status'), box = overlay.getByTestId('command');
  if (!provider.enabled) {
    await mic.click();
    await overlay.getByTestId('voice-enable').click();
    await until('cloud voice to be enabled', async () => (await s.state()).provider.enabled);
    await sleep(500); // let the overlay receive the new setting
  }

  // Preserve the synthesized signal as it enters Chromium's virtual microphone.
  await overlay.evaluate(() => {
    const devices = navigator.mediaDevices;
    const capture = devices.getUserMedia.bind(devices);
    devices.getUserMedia = (constraints) => capture({
      ...constraints,
      audio: { echoCancellation: false, autoGainControl: false, noiseSuppression: false }
    });
  });

  const phase = async () => (await status.getAttribute('data-phase')) || '';
  await mic.click();
  await until('listening', async () => (await phase()) === 'listening', 10000);
  await s.shot('listening');
  await sleep(seconds * 1000 + 2000);
  await mic.click();
  const outcome = await until('a transcript or a provider error', async () => {
    const p = await phase();
    return p && !['listening', 'transcribing', 'starting'].includes(p) && p;
  }, 45000);
  assert.equal(outcome, 'review', `voice ended with: ${outcome}`);
  const transcript = await box.inputValue();
  s.report.transcript = transcript;
  assert.match(transcript, /[\u0600-\u06FF]/, 'transcript is not Arabic');
  assert.ok(transcript.includes(NAME), 'the test recording did not yield the complete spoken name');
  assert.ok(!(await s.state()).task.state, 'the transcript must wait for the user before doing anything');
  await s.shot('transcript');
  s.check('Gemini transcribed the clip into the field for review', { transcript });

  await box.press('Enter');
  const plan = await s.task('approval', 60000);
  assert.equal(plan.utterances[0].source, 'voice');
  assert.equal(plan.utterances[0].text, transcript.trim());
  assert.equal(plan.app, 'chrome-bookmarks');
  assert.equal(plan.plan.args.folder_name, NAME);
  assert.equal(everywhere(file().bookmark_bar, NAME), 0, 'nothing may be written before approval');
  await s.shot('approval');
  s.check('Voice-sourced request planned with the spoken name', { source: plan.utterances[0].source, name: plan.plan.args.folder_name });

  await overlay.getByTestId('approve').click();
  const done = await s.task('verified', 60000);
  await until('the folder on disk', () => barFolders().includes(NAME), 20000);
  const roots = file();
  assert.equal(barFolders().filter((n) => n === NAME).length, 1);
  assert.equal(Object.values(roots).reduce((n, r) => n + everywhere(r, NAME), 0), 1);
  await s.shot('verified');
  s.check('Chrome Bookmarks file holds exactly one spoken-name folder under the Bookmarks Bar',
    { bookmarkBarFolders: barFolders(), verification: done.verification.status });
  await u.close();
};
