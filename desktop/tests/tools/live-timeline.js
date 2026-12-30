'use strict';
// Summarises reply audio in a live scenario report: how much arrived, how much was scheduled,
// chunk sizes and how fast it came. Usage: node tests/tools/live-timeline.js [scenario]
const path = require('node:path');
const { timeline = [] } = require(path.join(__dirname, '..', '..', 'artifacts', 'e2e', process.argv[2] || 'live', 'report.json'));

const audio = timeline.filter((e) => e.type === 'audio');
const plays = timeline.filter((e) => e.type === 'play');
const received = audio.reduce((n, e) => n + e.bytes, 0) / 48000;
const played = plays.reduce((n, e) => n + e.seconds, 0);
const sizes = audio.map((e) => e.bytes / 48).sort((a, b) => a - b);
// A reply is a run of chunks with less than 600 ms between arrivals.
const replies = [];
for (const e of audio) {
  const last = replies.at(-1);
  if (last && e.at - last.end < 600) { last.end = e.at; last.seconds += e.bytes / 48000; last.chunks++; } else replies.push({ start: e.at, end: e.at, seconds: e.bytes / 48000, chunks: 1 });
}
console.log({
  chunks: audio.length, receivedSeconds: +received.toFixed(2), scheduledSeconds: +played.toFixed(2),
  chunkMs: sizes.length && { min: sizes[0], median: sizes[sizes.length >> 1], max: sizes.at(-1) },
  playStops: timeline.filter((e) => e.type === 'play-stop').length, barges: timeline.filter((e) => e.type === 'barge').length,
  replies: replies.map((r) => ({ chunks: r.chunks, audioSeconds: +r.seconds.toFixed(2), arrivedOverSeconds: +((r.end - r.start) / 1000).toFixed(2) }))
});
