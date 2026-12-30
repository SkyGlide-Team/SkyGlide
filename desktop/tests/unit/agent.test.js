'use strict';
// The loop, the safety rules and the conversation, with a scripted model and a fake desktop.
// These prove the machinery. They say nothing about how clever a real model is.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Agent, createSession } = require('../../src/agent/agent');
const { parseDecision } = require('../../src/agent/actions');
const { judge } = require('../../src/agent/policy');
const { TaskManager } = require('../../src/core/tasks');
const { SkillStore, RunStore } = require('../../src/core/store');

const el = (id, role, name, more = {}) => ({ id, role, name, box: [100 * id, 100, 80, 40], ...more });
class FakeHost {
  constructor() { this.sent = []; this.process = 'notepad'; this.elements = [el(1, 'Button', 'Save'), el(2, 'Button', 'Delete'), el(3, 'Edit', 'Name'), el(4, 'Edit', 'Password', { state: 'password' })]; }
  async call(cmd, args, { signal } = {}) {
    if (signal?.aborted) throw Object.assign(new Error('x'), { code: 'cancelled' });
    if (cmd === 'observe') return { window: { window: 5, process: this.process, app: 'App', title: this.title || 'T', box: [0, 0, 1000, 1000] }, windows: [], elements: this.elements, area: [0, 0, 1000, 1000], more: 0, shot: args.shot ? 'IMG' : undefined };
    this.sent.push([cmd, args]);
    if (this.slow) await new Promise((ok, no) => { const t = setTimeout(ok, this.slow); signal?.addEventListener('abort', () => { clearTimeout(t); no(Object.assign(new Error('x'), { code: 'cancelled' })); }); });
    return cmd === 'read' ? 'text' : true;
  }
}
const act = (...actions) => JSON.stringify({ say: null, actions, finish: null });
const done = (message = 'تم') => JSON.stringify({ actions: [], finish: { status: 'done', message } });
const yes = '{"achieved":true,"evidence":"ظاهر","missing":null}';
/** @param replies strings, or functions of the request that return a string */
function brain(replies) {
  const seen = [];
  const think = async (o) => { seen.push(o); const r = replies.shift(); if (r === undefined) throw new Error('the script ended'); return typeof r === 'function' ? r(o) : r; };
  return { think, seen };
}
function make(replies, extra = {}) {
  const host = new FakeHost(), b = brain(replies);
  const agent = new Agent({ host, think: b.think, sight: () => 'full', findApp: async (name) => ({ name, id: 'x' }), settle: 1, ...extra });
  return { host, agent, seen: b.seen };
}
const run = (agent, text, more) => agent.run(createSession({ text, ...more }), {});

test('looks, acts, looks again, and a separate check confirms the result', async () => {
  const x = make([act({ type: 'type', element: 3, text: 'سلام' }), act({ type: 'click', element: 1 }), done('حفظته'), yes]);
  const r = await run(x.agent, 'اكتب سلام واحفظ');
  assert.equal(r.status, 'done');
  assert.equal(r.check.achieved, true);
  assert.deepEqual(x.host.sent.map((s) => s[0]), ['type', 'click']);
  assert.match(x.seen[1].user, /did: كتابة «سلام»/);
  assert.equal(x.seen[0].image, 'IMG');
});

test('titles of windows in other programs are not sent', async () => {
  const x = make([done(), yes]), call = x.host.call.bind(x.host);
  x.host.call = async (cmd, a, o) => { const r = await call(cmd, a, o); if (cmd === 'observe') r.windows = [{ window: 7, process: 'chrome', app: 'Google Chrome', title: 'My bank account' }, { window: 8, process: 'notepad', app: 'Notepad', title: 'notes.txt' }]; return r; };
  await run(x.agent, 'x');
  assert.match(x.seen[0].user, /Google Chrome/);
  assert.match(x.seen[0].user, /notes\.txt/);
  assert.doesNotMatch(x.seen.map((o) => o.user).join(), /bank/);
});

test('typing after a click in the same turn does not name the field that had focus before', async () => {
  const x = make([act({ type: 'click', element: 1 }, { type: 'type', text: 'نص' }), done(), yes]);
  x.host.elements[2].state = 'focused';
  const labels = [];
  await x.agent.run(createSession({ text: 'x' }), { onStep: (s) => { labels.push(s.label); return () => {}; } });
  assert.equal(labels.filter((l) => /نص/.test(l)).length, 1);
  assert.ok(labels.every((l) => !/«Name»/.test(l)), labels.join());
});

test('a claim the screen contradicts is sent back, and is a failure if it stays wrong', async () => {
  const no = '{"achieved":false,"evidence":"","missing":"الملف غير محفوظ"}';
  const x = make([done(), no, done(), no, done(), no]);
  const r = await run(x.agent, 'احفظ');
  assert.equal(r.code, 'not_achieved');
  assert.match(x.seen[2].user, /الملف غير محفوظ/);
});

test('consequential controls wait for approval, by id and by coordinates', async () => {
  for (const action of [{ type: 'click', element: 2 }, { type: 'click', x: 240, y: 120 }]) {
    const x = make([act(action)]);
    const r = await run(x.agent, 'احذفه');
    assert.equal(r.status, 'confirm');
    assert.match(r.label, /Delete/);
    assert.equal(x.host.sent.length, 0);
  }
});

test('an approval covers that one act on that control, and lapses if the screen changed', async () => {
  const x = make([act({ type: 'click', element: 2 }), done(), yes]);
  const s = createSession({ text: 'احذفه' });
  s.approved = (await x.agent.run(s, {})).pending;
  x.host.elements = [el(9, 'Button', 'Delete')]; // same control, new id
  assert.equal((await x.agent.run(s, {})).status, 'done');
  assert.deepEqual(x.host.sent.map(([c, a]) => [c, a.element]), [['click', 9]]);

  const y = make([act({ type: 'click', element: 2 }), done(), yes]);
  const q = createSession({ text: 'احذفه' });
  q.approved = (await y.agent.run(q, {})).pending;
  y.host.elements = [el(2, 'Button', 'Delete everything')];
  await y.agent.run(q, {});
  assert.equal(y.host.sent.length, 0);
  assert.match(y.seen[1].user, /screen changed/);
});

test('terminals, the Run box and password fields are refused whatever the model says', async () => {
  const w = (process, title = '') => ({ window: { process, title } });
  assert.equal(judge({ type: 'type', text: 'x' }, w('WindowsTerminal')).verdict, 'deny');
  assert.equal(judge({ type: 'key', keys: 'win+r' }, w('chrome')).verdict, 'deny');
  assert.equal(judge({ type: 'type', text: 'x' }, { ...w('chrome'), element: { role: 'Edit', state: 'focused,password' } }).verdict, 'deny');
  assert.equal(judge({ type: 'key', keys: 'delete' }, w('explorer')).verdict, 'confirm');
  assert.equal(judge({ type: 'key', keys: 'delete' }, w('EXCEL')).verdict, 'ok');
  assert.equal(judge({ type: 'type', text: 'هلا', enter: true }, w('WhatsApp')).verdict, 'confirm');
  assert.equal(judge({ type: 'click' }, { ...w('chrome'), element: { role: 'Button', name: 'إرسال' } }).verdict, 'confirm');
  assert.equal(judge({ type: 'click' }, { ...w('EXCEL'), element: { role: 'Button', name: 'Format Cells' } }).verdict, 'ok');
  assert.equal(judge({ type: 'click' }, { ...w('chrome'), element: { role: 'Hyperlink', name: 'How to delete a file in Windows 11, a long article title that is only something to read about' } }).verdict, 'ok');
  const x = make([act({ type: 'type', element: 4, text: 'secret' }), done(), yes]);
  await run(x.agent, 'سجل دخولي');
  assert.equal(x.host.sent.length, 0);
});

test('programs and files outside the user\'s folders are not opened', () => {
  const { agent } = make([]);
  const dir = fs.mkdtempSync(path.join(os.homedir(), '.sg-test-'));
  try {
    fs.writeFileSync(path.join(dir, 'a.exe'), ''); fs.writeFileSync(path.join(dir, 'a.xlsx'), '');
    assert.throws(() => agent.safePath(path.join(dir, 'a.exe')), { code: 'path_not_allowed' });
    assert.throws(() => agent.safePath('C:\\Windows\\win.ini'), { code: 'path_not_allowed' });
    assert.ok(agent.safePath(path.join(dir, 'a.xlsx')));
  } finally { fs.rmSync(dir, { recursive: true }); }
});

test('model replies outside the schema never reach the desktop', async () => {
  assert.ok(parseDecision('nonsense').error);
  assert.ok(parseDecision('{"actions":[{"type":"shell","command":"del *"}]}').error);
  assert.ok(parseDecision('{"actions":[{"type":"open_url","url":"file:///c:/x"}]}').error);
  assert.ok(parseDecision('{"actions":[{"type":"click","x":5000,"y":1}]}').error);
  assert.equal(parseDecision('```json\n{"actions":[{"type":"key","keys":"ctrl+s"}]}\n```').actions.length, 1);
  const x = make(['?', '?', '?']);
  assert.equal((await run(x.agent, 'x')).code, 'model_confused');
});

test('the same fruitless step ends the task instead of looping', async () => {
  const x = make(Array(8).fill(act({ type: 'click', element: 1 })));
  assert.equal((await run(x.agent, 'x')).code, 'no_progress');
});

test('a method is not finished until its required steps were carried out', async () => {
  const steps = [{ id: 's1', action: 'click', required: true, target: { role: 'Button', name: 'Save', app: 'notepad' } }, { id: 's2', action: 'fill', required: true, param: 'value1', target: { role: 'Edit', name: 'Other', app: 'notepad' } }];
  const x = make([act({ type: 'click', element: 1, step: 's1' }), done(), act({ type: 'type', element: 3, text: 'جديد', step: 's2' }), done(), yes]);
  const r = await run(x.agent, 'بطريقتي', { method: { name: 'م', objective: '', steps, values: { value1: 'جديد' }, covered: {} } });
  assert.equal(r.status, 'done');
  assert.match(x.seen[2].user, /not carried out: s2/);
  assert.deepEqual(r.method, { same: ['s1'], adapted: ['s2'], skipped: [] });
});

// ---- the conversation ------------------------------------------------------------------
function manager(replies, { blocked = null, slow = 0 } = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-a-')), x = make(replies);
  x.host.slow = slow;
  const desktop = { plan: async (t) => (t === 'افتح كروم' ? { kind: 'open_app', app: 'Google Chrome', description: '' } : /قلب/.test(t) ? { kind: 'paint_heart' } : null), run: async () => ({ status: 'verified', detail: 'opened' }) };
  const skills = new SkillStore(dir), tm = new TaskManager({ skills, runs: new RunStore(dir), adapters: {}, settings: () => ({ lang: 'ar', holdMs: 0 }), desktop, live: { engine: x.agent, ready: () => blocked, bind: async () => ({}) } });
  return { ...x, tm, skills };
}
const until = async (fn) => { const end = Date.now() + 5000; while (Date.now() < end) { if (fn()) return; await new Promise((r) => setTimeout(r, 4)); } throw new Error('timed out'); };

test('an empty library runs unseen requests live, including ones that used to need a skill', async () => {
  for (const said of ['كبّر الخط شوي وخله بولد', 'سوي مجلد باسم دراستي', 'افتحي الرسام وارسمي قلب']) {
    const x = manager([act({ type: 'click', element: 1 }), done(), yes]);
    await x.tm.handleText(said);
    await until(() => x.tm.task.state === 'verified');
    assert.equal(x.tm.task.agent, true);
    assert.match(x.seen[0].user, new RegExp(`LATEST REQUEST: ${said}`));
    assert.doesNotMatch(x.seen[0].user, /SAVED SKILLS/);
  }
});

test('follow-up requests carry the conversation, also after a quick open', async () => {
  const x = manager([act({ type: 'click', element: 1 }), done('شغلت الأول'), yes, act({ type: 'click', element: 1 }), done(), yes]);
  await x.tm.handleText('افتح كروم');
  await until(() => x.tm.task.state === 'verified');
  await x.tm.handleText('شغل أول نتيجة');
  await until(() => x.tm.task.agent && x.tm.task.state === 'verified');
  await x.tm.handleText('لا الثانية');
  await until(() => x.seen.length === 6 && x.tm.task.state === 'verified');
  assert.match(x.seen[3].user, /user: افتح كروم[\s\S]*user: شغل أول نتيجة\n {2}result: شغلت الأول/);
});

test('a correction in the middle of a step interrupts it and is understood in the same task', async () => {
  const x = manager([act({ type: 'type', element: 3, text: 'أحمر' }), act({ type: 'type', element: 3, text: 'بنفسجي' }), done(), yes], { slow: 3000 });
  await x.tm.handleText('خل اللون أحمر');
  await until(() => x.host.sent.length === 1);
  const id = x.tm.task.id;
  x.tm.freeze('input'); // the first keystroke, before the text is complete
  assert.equal(x.tm.task.state, 'paused');
  x.host.slow = 0;
  await x.tm.handleText('لا خله بنفسجي');
  await until(() => x.tm.task.state === 'verified');
  assert.equal(x.tm.task.id, id);
  assert.match(x.seen[1].user, /interrupted during[\s\S]*user \(new message, may correct the above\): لا خله بنفسجي/);
  assert.deepEqual(x.tm.task.trace.map((s) => s.status), ['stopped', 'done']);
});

test('stop is immediate and nothing runs after it; pause can be resumed', async () => {
  const x = manager([act({ type: 'click', element: 1 }, { type: 'click', element: 3 }), done(), yes], { slow: 3000 });
  await x.tm.handleText('x');
  await until(() => x.host.sent.length === 1);
  const at = Date.now();
  await x.tm.handleText('وقف');
  await until(() => x.tm.task.state === 'stopped');
  assert.ok(Date.now() - at < 500);
  await new Promise((r) => setTimeout(r, 30));
  assert.equal(x.host.sent.length, 1);

  const y = manager([act({ type: 'click', element: 1 }), done(), yes], { slow: 3000 });
  await y.tm.handleText('x');
  await until(() => y.host.sent.length === 1);
  y.tm.pause();
  y.host.slow = 0;
  y.tm.resume();
  await until(() => y.tm.task.state === 'verified');
});

test('yes approves the one risky act, and a refusal is told to the model', async () => {
  const x = manager([act({ type: 'click', element: 2 }), done(), yes]);
  await x.tm.handleText('احذفه');
  await until(() => x.tm.task.state === 'approval');
  assert.equal(x.host.sent.length, 0);
  await x.tm.handleText('ايه');
  await until(() => x.tm.task.state === 'verified');
  assert.equal(x.host.sent.length, 1);

  const y = manager([act({ type: 'click', element: 2 }), done('تركته'), yes]);
  await y.tm.handleText('احذفه');
  await until(() => y.tm.task.state === 'approval');
  await y.tm.handleText('لا خله');
  await until(() => y.tm.task.state === 'verified');
  assert.equal(y.host.sent.length, 0);
  assert.match(y.seen[1].user, /did not approve/);
});

test('a question is asked, and the answer continues the same task', async () => {
  const ask = JSON.stringify({ actions: [], finish: { status: 'ask', message: 'أي ملف؟', options: ['أ', 'ب'] } });
  const x = manager([ask, act({ type: 'click', element: 1 }), done(), yes]);
  await x.tm.handleText('افتح الملف حقي');
  await until(() => x.tm.task.state === 'clarify');
  assert.equal(x.tm.task.message.text, 'أي ملف؟');
  await x.tm.choose('agent', 'ب');
  await until(() => x.tm.task.state === 'verified');
  assert.match(x.seen[1].user, /you asked: أي ملف؟[\s\S]*ب/);
});

test('without consent nothing is looked at or sent, and the reason is given', async () => {
  const x = manager([], { blocked: 'agent_sight_off' });
  assert.equal((await x.tm.handleText('كبّر الخط')).code, 'agent_sight_off');
  assert.equal(x.seen.length + x.host.sent.length, 0);
});
