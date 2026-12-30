'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { parse } = require('../../src/core/intent');
const { validate } = require('../../src/main/providers');

const name = (s, active) => parse(s, active).slots.folder_name;
const folderTask = { goal: 'create_folder' };

test('exact names survive Arabic, mixed script, spaces and polite endings', () => {
  assert.equal(name('سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي'), 'دراستي');
  assert.equal(name('أبغى مجلد بالمفضلة اسمه أبحاث AI 2027 لو سمحت'), 'أبحاث AI 2027');
  assert.equal(name('أنشئ مجلد في المفضلة باسم «بنفس طريقتي»'), 'بنفس طريقتي');
  assert.equal(name('create a bookmarks folder named Résumé Drafts using my method'), 'Résumé Drafts');
  assert.equal(name('سوي مجلد باسم إدارةُ المشاريع'), 'إدارةُ المشاريع');
  assert.equal(name('سوّي مجلد في لوحة التدريب باسم مشاريعي'), 'مشاريعي');
});

test('app is taken from the wording and otherwise left open', () => {
  assert.equal(parse('سوي مجلد بالمفضلة باسم س').app, 'chrome-bookmarks');
  assert.equal(parse('سوي مجلد في لوحة التدريب باسم س').app, 'practice-board');
  assert.equal(parse('سوي مجلد باسم س').app, undefined);
});

test('a correction changes the name only while a task is pending', () => {
  assert.deepEqual(parse('لا، سمّه مصادري', folderTask), { kind: 'modify', slots: { folder_name: 'مصادري' } });
  assert.equal(name('غيّر الاسم إلى مصادر البحث', folderTask), 'مصادر البحث');
  assert.equal(name('no, call it Sources', folderTask), 'Sources');
  assert.equal(parse('لا، سمّه مصادري').kind, 'unknown');
});

test('a missing name is reported, then answered literally', () => {
  const p = parse('سوي لي مجلد بالمفضلة');
  assert.equal(p.kind, 'new');
  assert.equal(p.slots.folder_name, undefined);
  assert.equal(name('مراجع Q1', { goal: 'create_folder', missing: 'folder_name' }), 'مراجع Q1');
});

test('control words match whole utterances only', () => {
  assert.equal(parse('وقف').kind, 'stop');
  for (const s of ['وقفي', 'وقفى', 'وقفيه', 'وقّفها', 'أوقفي', 'توقفي', 'وقفي الآن']) assert.equal(parse(s).kind, 'stop', s);
  assert.equal(parse('stop!').kind, 'stop');
  assert.equal(parse('لا خلاص', folderTask).kind, 'cancel');
  assert.equal(name('create a folder named Stop'), 'Stop');
});

test('unrelated and negated requests produce no plan', () => {
  assert.equal(parse('كيف الجو اليوم؟').kind, 'unknown');
  assert.equal(parse('لا تسوي مجلد باسم دراستي').kind, 'unknown');
  assert.equal(parse('احذف كل المجلدات').kind, 'unknown');
});

test('Excel values are bound from Arabic and English', () => {
  const ar = parse('ميّز المصاريف في January.xlsx بالنطاق C4:C12 أكبر من ١٠٠٠ باللون البنفسجي');
  assert.equal(ar.goal, 'highlight_greater_than');
  assert.deepEqual(ar.slots, { target_range: 'C4:C12', threshold: 1000, highlight_style: 'purple', workbook: 'January.xlsx' });
  const en = parse('highlight cells D5:D9 greater than 1,250.5 in green in February.xlsx');
  assert.deepEqual(en.slots, { target_range: 'D5:D9', threshold: 1250.5, highlight_style: 'green', workbook: 'February.xlsx' });
});

test('a cloud suggestion is refused unless the name is a literal span of the request', () => {
  const o = { kind: 'new', goal: 'create_folder', app: null, folder_name: 'دراستي' };
  assert.equal(validate(o, 'ودي أجمع روابطي تحت دراستي').slots.folder_name, 'دراستي');
  assert.equal(validate({ ...o, folder_name: 'دراسات' }, 'ودي أجمع روابطي تحت دراستي'), null);
  assert.equal(validate({ kind: 'run_shell' }, 'x'), null);
});
