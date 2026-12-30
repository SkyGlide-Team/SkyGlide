'use strict';
// Read-only search of file NAMES in the usual user folders. File contents are never opened.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { norm } = require('../core/text');

const LIMITS = { depth: 4, entries: 30000, ms: 6000, matches: 50 };

function defaultRoots() {
  if (process.env.SKYGLIDE_SEARCH_ROOTS) return process.env.SKYGLIDE_SEARCH_ROOTS.split(path.delimiter).filter(Boolean);
  const bases = [os.homedir(), process.env.OneDrive].filter(Boolean);
  return bases.flatMap((b) => ['Desktop', 'Documents', 'Downloads'].map((d) => path.join(b, d)));
}

async function findFiles(query, { roots = defaultRoots(), signal, limits = LIMITS } = {}) {
  const terms = norm(query).split(' ').map((w) => w.replace(/^ال(?=\S{3})/, '')).filter(Boolean);
  const matches = [];
  let seen = 0, partial = false;
  const end = Date.now() + limits.ms;
  const queue = [...new Set(roots.map((r) => path.resolve(r)))].map((dir) => ({ dir, depth: 0 }));
  while (queue.length && terms.length) {
    if (signal?.aborted) return { matches, partial: true, stopped: true };
    if (seen >= limits.entries || Date.now() > end || matches.length >= limits.matches) { partial = true; break; }
    const { dir, depth } = queue.shift();
    let entries;
    try { entries = await fs.promises.readdir(dir, { withFileTypes: true }); } catch { continue; }
    for (const e of entries) {
      seen++;
      if (e.name.startsWith('.') || e.name.startsWith('~$') || e.name === 'node_modules' || e.isSymbolicLink()) continue;
      const full = path.join(dir, e.name);
      const name = norm(e.name);
      if (terms.every((t) => name.includes(t))) matches.push(full);
      if (e.isDirectory() && depth < limits.depth) queue.push({ dir: full, depth: depth + 1 });
    }
  }
  return { matches, partial };
}

module.exports = { findFiles, defaultRoots };
