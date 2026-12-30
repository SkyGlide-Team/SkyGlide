'use strict';

const RATE = 16000;
const QUIETEST = 0.006, NORMAL = 0.017, LOUDEST = 0.025;

function wavFromPcm(pcm) {
  const header = Buffer.alloc(44);
  header.write('RIFF'); header.writeUInt32LE(36 + pcm.length, 4);
  header.write('WAVEfmt ', 8); header.writeUInt32LE(16, 16);
  header.writeUInt16LE(1, 20); header.writeUInt16LE(1, 22);
  header.writeUInt32LE(RATE, 24); header.writeUInt32LE(RATE * 2, 28);
  header.writeUInt16LE(2, 32); header.writeUInt16LE(16, 34);
  header.write('data', 36); header.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([header, pcm]);
}

/** Two parts of one sentence, with a short breath between them. */
const joinWav = (a, b) => wavFromPcm(Buffer.concat([a.subarray(44), Buffer.alloc(RATE * 0.25 * 2), b.subarray(44)]));

/** Quiet speech is transcribed badly, so raise it to a normal level first. */
function louder(pcm) {
  let peak = 1;
  for (let i = 0; i < pcm.length; i += 2) peak = Math.max(peak, Math.abs(pcm.readInt16LE(i)));
  const gain = Math.min(16, 16000 / peak);
  if (gain <= 1.5) return pcm;
  const out = Buffer.alloc(pcm.length);
  for (let i = 0; i < pcm.length; i += 2) out.writeInt16LE(Math.round(pcm.readInt16LE(i) * gain), i);
  return out;
}

/** Detect local speech as it happens, independently of network and provider turn-taking. */
class SpeechActivity {
  constructor({ onStart, onUtterance, strict = () => false }) {
    Object.assign(this, { onStart, onUtterance, strict });
    this.recent = [];
    this.reset();
  }

  reset() {
    this.pre = [];
    this.speech = null;
    this.loud = 0;
    this.quiet = 0;
    this.total = 0;
  }

  push(data) {
    const samples = data.length / 2;
    if (!samples) return;
    let squares = 0;
    for (let i = 0; i < data.length; i += 2) squares += (data.readInt16LE(i) / 32768) ** 2;
    const duration = samples / RATE * 1000;
    const level = Math.sqrt(squares / samples);
    // Quiet microphones differ a lot, so compare with the quietest moment of the last 1.5 seconds.
    this.recent.push({ level, duration });
    while (this.recent.length > 1 && this.recent.reduce((n, r) => n + r.duration, 0) > 1500) this.recent.shift();
    const floor = Math.min(...this.recent.map((r) => r.level));
    // A false alarm stops a running task, so that case needs normal loudness.
    const speaking = level >= Math.max(this.strict() ? NORMAL : QUIETEST, Math.min(LOUDEST, floor * 3));

    if (!this.speech) {
      this.pre.push(data);
      while (this.pre.length > 1 && this.pre.reduce((n, p) => n + p.length, 0) > RATE * 0.32 * 2) this.pre.shift();
      this.loud = speaking ? this.loud + duration : 0;
      if (this.loud < 80) return;
      this.speech = this.pre;
      this.total = this.speech.reduce((n, p) => n + p.length, 0) / (RATE * 2) * 1000;
      this.pre = [];
      this.onStart();
      return;
    }

    this.speech.push(data);
    this.quiet = speaking ? 0 : this.quiet + duration;
    this.total += duration;
    if (this.quiet < 500 && this.total < 20000) return;
    const pcm = Buffer.concat(this.speech);
    this.reset();
    this.onUtterance(wavFromPcm(louder(pcm)));
  }
}
module.exports = { SpeechActivity, wavFromPcm, joinWav };
