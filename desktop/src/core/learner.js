'use strict';
const { validateWorkflow } = require('../agent/workflow');
const SUPPORTED = new Set(['click', 'fill', 'press']);

/**
 * Turn one recorded demonstration into a reviewable candidate. Everything here comes
 * from the recorded events and the observed before/after state, never from a template.
 */
function learnFolderMethod(rec) {
  const { app, events = [], before, after, effectAt } = rec;
  const issues = [];
  const known = new Set(before.folders.map((f) => f.id));
  const added = after.folders.filter((f) => !known.has(f.id));
  if (added.length === 0) issues.push('no_effect');
  if (added.length > 1) issues.push('multiple_effects');
  const created = added.length === 1 ? added[0] : null;

  // Selecting the parent is a scope requirement, not a replayed coordinate.
  let used = events.filter((e) => e.target.role !== 'treeitem');
  if (created && effectAt) {
    // The page and the app keep their own clocks, a few milliseconds apart, and the act that saved comes just before its effect.
    const upTo = used.filter((e) => e.t <= effectAt + 60);
    if (upTo.length) used = upTo;
  }

  const steps = used.map((e, i) => ({
    id: `s${i + 1}`, action: e.action, target: e.target,
    ...(e.action === 'fill' ? { example: e.value } : {}),
    ...(e.action === 'press' ? { key: e.key } : {}),
    required: true, commit: false, provenance: 'observed', evidence: { t: e.t }
  }));

  if (created) {
    const fills = steps.filter((s) => s.action === 'fill' && s.example === created.title);
    if (fills.length === 1) fills[0].param = 'folder_name';
    else issues.push('name_not_matched');
    const last = steps[steps.length - 1];
    if (last && last.action !== 'fill') last.commit = true;
  }

  return {
    goal: 'create_folder', app, issues, steps,
    params: [{ name: 'folder_name', type: 'string', required: true, example: created ? created.title : null, provenance: 'observed' }],
    scope: created ? { parentKey: created.parentKey, parentTitle: created.parentTitle, provenance: 'observed' } : null,
    effect: created ? { type: 'folder_created', parentKey: created.parentKey, provenance: 'observed' } : null,
    route: routeOf(steps)
  };
}

const routeOf = (steps) => steps.filter((s) => s.action !== 'fill').map((s) => s.action === 'press' ? s.key : s.target.name).join(' → ');

/** Returns a list of problems. An empty list means the version is executable. */
function validateVersion(v) {
  const p = [];
  if (v.goal === 'highlight_greater_than') {
    if (!v.rule || v.rule.type !== 'cellIs' || v.rule.operator !== 'greaterThan') p.push('unsupported_rule');
    return p;
  }
  if (v.goal === 'workflow') return validateWorkflow(v);
  if (v.goal !== 'create_folder') return ['unsupported_goal'];
  if (!v.scope || !v.scope.parentKey) p.push('no_scope');
  if (!v.steps || !v.steps.length) return [...p, 'no_steps'];
  for (const s of v.steps) {
    if (!SUPPORTED.has(s.action)) p.push('unsupported_step');
    if (!s.target || !s.target.role || (!s.target.name && !s.target.id)) p.push('weak_target');
    if (s.action === 'fill' && !s.param) p.push('unbound_text');
    if (s.action === 'press' && s.key !== 'Enter') p.push('unsupported_step');
  }
  if (v.steps.filter((s) => s.param === 'folder_name').length !== 1) p.push('name_not_bound');
  const commits = v.steps.filter((s) => s.commit);
  if (commits.length !== 1 || !v.steps[v.steps.length - 1].commit) p.push('commit_not_last');
  else if (!commits[0].required) p.push('commit_optional');
  return [...new Set(p)];
}

module.exports = { learnFolderMethod, validateVersion, routeOf };
