'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { route } = require('../../src/direct/route');
const { createDesktop } = require('../../src/direct/desktop');
const { heartPng, inspectHeartPng, docxParagraphs } = require('../../src/direct/files');

const APPS = ['Word', 'Paint', 'Notepad', 'Calculator', 'Google Chrome', 'Windows PowerShell', 'Visual Studio 2022', 'Visual Studio Code'].map((name) => ({ name, id: `id:${name}` }));
/** Fake script host: records gates that were allowed, answers like the real protocol. */
function fakeRunner({ gates = [], onGate: hook } = {}) {
  const ran = [];
  return {
    ran,
    async run(script, request, { signal, onGate } = {}) {
      if (script === 'catalog') return { result: APPS };
      ran.push({ script, request });
      for (const g of gates) {
        if (signal?.aborted) return { stopped: true };
        onGate?.(g);
        this.ran.push({ gate: g });
        hook?.(g);
      }
      return { result: {} };
    }
  };
}
const desk = (runner = fakeRunner(), extra) => createDesktop({ outputDir: fs.mkdtempSync(path.join(os.tmpdir(), 'sg-d-')), runner, ...extra });

test('the two example requests route to Word and Paint', async () => {
  const d = desk();
  const poem = await d.plan('افتحي ورد واكتبي قصيدة');
  assert.equal(poem.kind, 'word_write');
  assert.equal(poem.mode, 'compose');
  const voicePoem = await d.plan('افتِح الـ Word واكتُب قصيدةً عربيةً طويلةً من 20 بيتاً.');
  assert.equal(voicePoem.kind, 'word_write');
  assert.equal(voicePoem.mode, 'compose');
  assert.equal((await d.plan('افتحي الرسام وارسمي قلب')).kind, 'paint_heart');
  assert.equal((await d.plan('إفتح يا رسام وارسم قلب')).kind, 'paint_heart');
  assert.equal((await d.plan('Open Word and write a poem about the sea')).mode, 'compose');
  assert.equal((await d.plan('draw a heart')).kind, 'paint_heart');
  assert.equal((await d.plan('اكتب قصيدة عن البحر في وورد')).request, 'قصيدة عن البحر');
  assert.equal((await d.plan('افتح الحاسبة')).app, 'Calculator');
});

test('literal text is kept character for character', () => {
  assert.equal(route('افتح وورد واكتب: مرحباً بكم في SkyGlide ٢٠٢٧!').literal, 'مرحباً بكم في SkyGlide ٢٠٢٧!');
  assert.equal(route('open notepad and type "poem"').literal, 'poem');
  assert.equal(route('open word and write Buy milk, then call Sara.').literal, 'Buy milk, then call Sara.');
  assert.equal(route('افتح وورد واكتب مجلد المشروع').literal, 'مجلد المشروع');
});

test('learned-skill and unrelated requests are left alone', () => {
  for (const s of [
    'سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي', 'ميّز المصاريف في January.xlsx بالنطاق C4:C12 أكبر من 1000',
    'open excel and highlight C4:C12', 'افتح المفضلة وسوي مجلد', 'وقف', 'لا تفتح وورد', 'كيف الجو اليوم؟', 'write me something', 'highlight cells D5:D9'
  ]) assert.equal(route(s), null, s);
});

test('ambiguous, missing, unsafe and unsupported requests fail with a code', async () => {
  const d = desk();
  await assert.rejects(d.plan('open visual studio'), { code: 'app_ambiguous' });
  await assert.rejects(d.plan('open photoshop'), { code: 'app_not_found' });
  await assert.rejects(d.plan('open windows powershell'), { code: 'app_not_allowed' });
  await assert.rejects(d.plan('افتح الرسام وارسم بيت'), { code: 'drawing_unsupported' });
  await assert.rejects(d.plan('open calculator and write 5'), { code: 'write_unsupported_app' });
});

test('an aborted signal runs nothing, and stop between actions prevents the next one', async () => {
  const runner = fakeRunner();
  const d = desk(runner);
  const p = await d.plan('افتحي الرسام وارسمي قلب');
  const before = new AbortController();
  before.abort();
  assert.equal((await d.run(p, { signal: before.signal })).status, 'stopped');
  assert.equal(runner.ran.length, 0);

  const mid = new AbortController();
  const gated = fakeRunner({ gates: ['open_word', 'new_document', 'line:1', 'save'], onGate: (g) => { if (g === 'new_document') mid.abort(); } });
  const d2 = desk(gated);
  const result = await d2.run(await d2.plan('افتحي ورد واكتبي قصيدة'), { signal: mid.signal });
  assert.equal(result.status, 'stopped');
  assert.deepEqual(gated.ran.filter((x) => x.gate).map((x) => x.gate), ['open_word', 'new_document']);
});

test('stop while the model is writing never reaches Word', async () => {
  const runner = fakeRunner();
  const stop = new AbortController();
  const d = desk(runner, { generateText: () => { stop.abort(); return new Promise(() => {}); } });
  assert.equal((await d.run(await d.plan('افتحي ورد واكتبي قصيدة'), { signal: stop.signal })).status, 'stopped');
  assert.equal(runner.ran.length, 0);
});

test('right-to-left and empty paragraphs are read from a .docx', () => {
  const name = Buffer.from('word/document.xml');
  const xml = Buffer.from('<w:body><w:p w:rsidR="1"><w:pPr><w:bidi/></w:pPr><w:r><w:t>سطر &amp; أول</w:t></w:r></w:p><w:p/><w:p><w:r><w:t xml:space="preserve">ثانٍ </w:t></w:r></w:p></w:body>');
  // A minimal stored zip: one local entry, one central entry, end record.
  const local = Buffer.alloc(30), central = Buffer.alloc(46), end = Buffer.alloc(22);
  local.writeUInt32LE(0x04034b50, 0); local.writeUInt32LE(xml.length, 18); local.writeUInt16LE(name.length, 26);
  central.writeUInt32LE(0x02014b50, 0); central.writeUInt32LE(xml.length, 20); central.writeUInt16LE(name.length, 28);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(1, 10); end.writeUInt32LE(local.length + name.length + xml.length, 16);
  assert.deepEqual(docxParagraphs(Buffer.concat([local, name, xml, central, name, end])), ['سطر & أول', '', 'ثانٍ ']);
});

test('the heart image is a real PNG that reads back', () => {
  assert.equal(inspectHeartPng(heartPng()).ok, true);
});

test('spoken searches keep the exact query and know web from computer', () => {
  const web = 'رؤية السعودية 2030';
  for (const s of [`افتحي كروم وابحثي عن ${web}`, `ابحثي في كروم عن ${web}.`, `ابحثي عن ${web} في قوقل`, `دوري لي في النت على ${web}`, `افتح المتصفح وابحث عن ${web}`, `ممكن تبحثين في جوجل كروم عن ${web} لو سمحتي`]) {
    assert.deepEqual(route(s), { app: 'google chrome', verb: 'search', scope: 'web', query: web }, s);
  }
  assert.equal(route('search google for Saudi Vision 2030').query, 'Saudi Vision 2030');
  assert.equal(route('ابحثي في كروم عن السياحة في السعودية').query, 'السياحة في السعودية');
  for (const s of ['ابحثي في جهازي عن ملف تقرير الاختبار', 'دوري على ملف تقرير الاختبار', 'ابحثي عن تقرير الاختبار في ملفاتي']) {
    assert.deepEqual(route(s), { app: 'files', verb: 'search', scope: 'local', query: 'تقرير الاختبار' }, s);
  }
  assert.equal(route('ابحثي عن رؤية السعودية').scope, null);
  assert.equal(route('لا تبحثي في كروم عن شيء'), null);
  assert.equal(route('افتح وورد واكتب ابحثي عن السعادة').literal, 'ابحثي عن السعادة');
});

test('an unclear search asks where, then searches what was asked', async () => {
  const d = desk();
  await assert.rejects(d.plan('ابحثي عن رؤية السعودية'), { code: 'search_target_unclear' });
  const p = await d.plan('في كروم');
  assert.equal(p.kind, 'web_search');
  assert.equal(p.query, 'رؤية السعودية');
  assert.equal(await d.plan('في كروم'), null);
});

test('a computer search matches names only and reports what it found', async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'sg-find-'));
  fs.mkdirSync(path.join(root, 'work'));
  fs.writeFileSync(path.join(root, 'work', 'تقرير الاختبار.txt'), 'synthetic');
  fs.writeFileSync(path.join(root, 'other.txt'), 'تقرير الاختبار');
  const runner = fakeRunner();
  const d = desk(runner, { searchRoots: [root] });
  const found = await d.run(await d.plan('ابحثي في جهازي عن ملف تقرير الاختبار'));
  assert.equal(found.status, 'verified');
  assert.deepEqual(found.matches.map((f) => path.basename(f)), ['تقرير الاختبار.txt']);
  assert.equal(runner.ran[0].script, 'reveal');
  const none = await d.run(await d.plan('ابحثي في جهازي عن ملف غير موجود أبداً'));
  assert.deepEqual(none.matches, []);
});

test('a dropped letter still opens the one close app, and unrelated names fail', async () => {
  const d = desk();
  for (const s of ['افتحي كرم', 'افتحي كروما', 'افتحي كرووب', 'open chrom']) assert.equal((await d.plan(s)).app, 'Google Chrome', s);
  assert.equal((await d.plan('افتحي الحاسب')).app, 'Calculator');
  for (const s of ['افتحي فوتوشوب', 'افتحي كتاب', 'افتحي قلم', 'open photoshop', 'افتحي من']) await assert.rejects(d.plan(s), { code: 'app_not_found' }, s);
});

test('installed apps are found by their Arabic names', async () => {
  const spoken = {
    Camera: ['الكاميرا'], Photos: ['الصور'], 'Microsoft Store': ['المتجر'], WhatsApp: ['واتساب', 'الواتساب', 'الواتس اب'],
    Spotify: ['سبوتيفاي'], Calendar: ['التقويم'], Clock: ['الساعة'], 'Microsoft Teams': ['تيمز', 'Teams'], Outlook: ['الأوتلوك']
  };
  const names = [...Object.keys(spoken), 'Microsoft Teams (work or school)'];
  const d = desk({ run: async () => ({ result: names.map((name) => ({ name, id: `id:${name}` })) }) });
  for (const [app, said] of Object.entries(spoken)) {
    for (const s of said) assert.equal((await d.plan(`افتحي ${s}`)).app, app, s);
  }
  // A missing app that starts with و is missing, not a second action.
  await assert.rejects(d.plan('افتحي ويكيبيديا'), { code: 'app_not_found' });
  await assert.rejects(d.plan('افتحي الصور واحذفيها'), { code: 'action_unsupported' });
});

test('Chrome opens for every common way of asking', async () => {
  const d = desk();
  for (const s of ['افتح كروم', 'افتحي كروم.', 'إفتحي الكروم', 'افتحى كروم', 'فتحي كروم', 'افتحي لي كروم', 'افتحي متصفح كروم', 'افتحي قوقل كروم', 'افتحي غوغل كروم',
    'افتحي الـ Chrome', 'افتحي Google Chrome', 'ممكن تفتحين كروم؟', 'تقدرين تفتحي كروم', 'طيب افتحي كروم', 'سكاي قلايد افتحي كروم', 'افتحي كروم لو سمحتي', 'شغلي كروم الحين', 'open chrome please']) {
    const p = await d.plan(s);
    assert.equal(p?.kind, 'open_app', s);
    assert.equal(p.app, 'Google Chrome', s);
  }
  assert.equal(route('افتح وورد واكتب شكرا لو سمحت').literal, 'شكرا لو سمحت');
});
