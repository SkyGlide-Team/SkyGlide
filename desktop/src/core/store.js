'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { validateVersion, routeOf } = require('./learner');

const newId = (prefix) => `${prefix}_${Date.now().toString(36)}${crypto.randomBytes(3).toString('hex')}`;

function canonical(v) {
  if (Array.isArray(v)) return '[' + v.map(canonical).join(',') + ']';
  if (v && typeof v === 'object') {
    return '{' + Object.keys(v).filter((k) => v[k] !== undefined).sort().map((k) => JSON.stringify(k) + ':' + canonical(v[k])).join(',') + '}';
  }
  return JSON.stringify(v === undefined ? null : v);
}
const digest = (v) => crypto.createHash('sha256').update(canonical(v)).digest('hex');

function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  const fd = fs.openSync(tmp, 'w');
  try { fs.writeSync(fd, JSON.stringify(value, null, 2)); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
  fs.renameSync(tmp, file);
}
function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch (e) {
    if (e.code === 'ENOENT') return fallback;
    // Keep an unreadable file for inspection rather than silently replacing it.
    fs.copyFileSync(file, `${file}.corrupt-${Date.now()}`);
    return fallback;
  }
}

/** Only method fields are kept in a version; recorded values stay as examples. */
function versionBody(c) {
  return JSON.parse(JSON.stringify({
    goal: c.goal, app: c.app, steps: c.steps || [], params: c.params, scope: c.scope || null,
    rule: c.rule || null, effect: c.effect || null, recordingId: c.recordingId || null,
    // Absent on older kinds of skill, so their digests stay valid.
    ...(c.goal === 'workflow' && { objective: c.objective || '' })
  }));
}

class SkillStore {
  constructor(dir) { this.file = path.join(dir, 'skills.json'); this.reload(); }
  reload() { this.data = readJson(this.file, { skills: [] }); return this.data.skills; }
  save() { writeJson(this.file, this.data); }
  list() { return this.data.skills; }
  get(id) { return this.data.skills.find((s) => s.id === id); }

  saveReviewed({ skillId, name, aliases = [], candidate, edited = false }) {
    if (candidate.issues && candidate.issues.length) throw new Error(`unresolved: ${candidate.issues.join(', ')}`);
    const body = versionBody(candidate);
    const problems = validateVersion(body);
    if (problems.length) throw new Error(`invalid: ${problems.join(', ')}`);
    if (!name || !name.trim()) throw new Error('invalid: name_required');
    let skill = skillId && this.get(skillId);
    if (skill && (skill.goal !== body.goal || skill.app !== body.app)) throw new Error('invalid: different_goal');
    if (!skill) {
      skill = { id: newId('sk'), goal: body.goal, app: body.app, archived: false, preferred: false, versions: [], verified: {} };
      this.data.skills.push(skill);
    }
    skill.name = name.trim();
    skill.aliases = aliases.map((a) => a.trim()).filter(Boolean);
    const version = {
      ...body, id: newId('v'), n: skill.versions.length + 1, createdAt: new Date().toISOString(),
      route: routeOf(body.steps), userEdited: !!edited, digest: digest(body)
    };
    skill.versions.push(version);
    skill.activeVersion = version.id;
    this.save();
    return { skill, version };
  }

  activeVersion(skill) {
    const v = skill.versions.find((x) => x.id === skill.activeVersion);
    return v && this.isIntact(v) ? v : null;
  }
  isIntact(v) { return digest(versionBody(v)) === v.digest && validateVersion(v).length === 0; }

  update(id, patch) {
    const s = this.get(id);
    if (!s) throw new Error('unknown skill');
    if (typeof patch.name === 'string' && patch.name.trim()) s.name = patch.name.trim();
    if (Array.isArray(patch.aliases)) s.aliases = patch.aliases.map(String).map((a) => a.trim()).filter(Boolean);
    if (typeof patch.archived === 'boolean') s.archived = patch.archived;
    if (patch.preferred === true && s.goal !== 'workflow') {
      for (const o of this.data.skills) if (o.app === s.app && o.goal === s.goal) o.preferred = o.id === id;
    }
    if (patch.activeVersion && s.versions.some((v) => v.id === patch.activeVersion)) s.activeVersion = patch.activeVersion;
    this.save();
    return s;
  }
  remove(id) { this.data.skills = this.data.skills.filter((s) => s.id !== id); this.save(); }
  markVerified(skillId, versionId, runId) {
    const s = this.get(skillId);
    if (!s) return;
    (s.verified[versionId] ||= []).push(runId);
    this.save();
  }
}

const TERMINAL = new Set(['verified', 'completed', 'mismatch', 'blocked', 'stopped', 'uncertain', 'cancelled']);

class RunStore {
  constructor(dir) {
    this.dir = path.join(dir, 'runs');
    fs.mkdirSync(this.dir, { recursive: true });
  }
  put(run) { writeJson(path.join(this.dir, `${run.id}.json`), run); }
  get(id) { return /^[\w-]+$/.test(id) ? readJson(path.join(this.dir, `${id}.json`), null) : null; }
  list() {
    return fs.readdirSync(this.dir).filter((f) => f.endsWith('.json'))
      .map((f) => readJson(path.join(this.dir, f), null)).filter(Boolean)
      .sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1));
  }
  /** A run cut off by an app exit is never resumed or repeated. */
  recover() {
    for (const run of this.list()) {
      if (TERMINAL.has(run.state)) continue;
      run.state = run.commitIntentAt ? 'uncertain' : 'stopped';
      run.message = { code: run.commitIntentAt ? 'restart_after_commit' : 'restart_before_commit' };
      this.put(run);
    }
  }
}

module.exports = { SkillStore, RunStore, TERMINAL, digest, newId, readJson, writeJson };
