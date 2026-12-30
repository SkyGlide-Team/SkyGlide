'use strict';
// Prints the evidence of the last live run without the audio frame entries.
const r = require(`../artifacts/e2e/${process.argv[2] || 'live'}/report.json`);
for (const c of r.checks) console.log(c.name, JSON.stringify(c.evidence));
let frames = 0;
const start = r.timeline?.[0]?.at;
for (const { at, ...e } of r.timeline || []) {
  if (['audio', 'play', 'play-stop'].includes(e.type)) { frames++; continue; }
  console.log(((at - start) / 1000).toFixed(2).padStart(7), JSON.stringify(e), frames ? `(${frames} audio events before)` : '');
  frames = 0;
}
