'use strict';
const { fold, norm, literalAfter } = require('./text');

// Whole-utterance control words, so a folder may still be called "Stop".
const CONTROL = [
  ['stop', /^(?:(?:(?:ا?وقفي?)(?:ه|ها)?|توقفي?|قف|ستوب)(?: الان| الحين| خلاص| كل شي| المهمه)?|stop(?: it| now)?)$/],
  ['cancel', /^(?:(?:الغ|الغي|الغها|الغيها|كنسل)(?: المهمه| الطلب)?|خلاص لا|لا خلاص|cancel(?: it| that)?|never ?mind)$/],
  ['pause', /^(?:انتظر|استني|لحظه|وقف مؤقتا?|pause|wait|hold on)$/],
  ['resume', /^(?:كمل|كملي|واصل|واصلي|استمر|استمري|resume|continue|go on)$/],
  ['approve', /^(?:وافق|موافق|موافقه|نفذ|نفذي|ابدئي التنفيذ|approve|go ahead)$/]
];

const SEP = '(?=[\\s:،,"«“\'‘]|$)';
const NAME_MARK = new RegExp('(?:^|[\\s،,])(?:و)?(?:باسم|اسمه|اسمها|سمه|سميه|سمها|named|called|call it|name it|with (?:the )?name)' + SEP, 'g');
const CHANGE_NAME = new RegExp('(?:^|[\\s،,])(?:(?:غير|بدل|عدل|خل|خلي) (?:ال)?اسم(?:ه)?(?: الي| ل)?|(?:خله|خليه|خليها)|(?:change|set) (?:the )?name to|rename (?:it )?to|make it)' + SEP);
const REJECT = /^(?:لا|لاء|لأ|no|nope|actually|instead|بدل)(?=[\s،,.]|$)/;

const CREATE = /(?:^|\s)(?:و)?(?:سو|سوي|سويلي|اعمل|اعملي|انشي|انشئ|ضيف|اضف|حط|ابي|ابغي|ابغا|اريد|اصنع|create|make|add|new|want)(?=\s|$)/;
const FOLDER = /(?:^|\s)(?:ال|ل|لل)?(?:مجلد|مجلدا|فولدر|folder)(?=\s|[،,.:]|$)/;
const NEGATED = /(?:^|\s)(?:لا (?:تسو|تسوي|تعمل|تنشي|تضيف)|(?:do not|don't|never) (?:create|make|add))/;
const CHROME = /(?:مفضله|مفضلتي|بوكمارك|كروم|bookmark|favorite|chrome)/;
const PRACTICE = /(?:لوحه التدريب|التدريب|practice)/;

const HIGHLIGHT = /(?:^|\s)(?:و)?(?:ميز|لون|ظلل|ابرز|علم علي|طبق|highlight|colou?r|format|apply|mark)(?=\s|$)/;
const SHEETISH = /(?:مصاريف|مصروفات|خلايا|خليه|نطاق|اكسل|جدول|قاعده|اكبر من|expenses?|cells?|range|excel|rule|greater than|\.xls)/;
const RANGE = /(?:^|[^a-z0-9$])(\$?[a-z]{1,3}\$?\d{1,7}:\$?[a-z]{1,3}\$?\d{1,7})(?![a-z0-9])/;
const THRESHOLD = /(?:اكبر من|اعلي من|اكثر من|فوق|تتجاوز|يتجاوز|الحد(?: الي| يكون)?|greater than|more than|above|over|threshold(?: to| of)?|>)\s*(-?\d[\d,٬]*(?:[.٫]\d+)?)/;
const WORKBOOK = /(?:^|[\s"«“])([^\s"«»“”\\/:*?<>|]+\.(?:xlsx|xlsm|xls|csv))/;
const COLORS = [
  ['light-red', /(?:احمر|حمراء|\bred\b)/], ['purple', /(?:بنفسجي|موف|purple|violet)/],
  ['yellow', /(?:اصفر|yellow)/], ['green', /(?:اخضر|green)/], ['blue', /(?:ازرق|blue)/]
];

function excelSlots(text, folded) {
  const slots = {};
  const f = folded.text;
  const range = f.match(RANGE);
  if (range) slots.target_range = range[1].replace(/\$/g, '').toUpperCase();
  const th = f.match(THRESHOLD);
  if (th) slots.threshold = Number(th[1].replace(/[,٬]/g, '').replace('٫', '.'));
  const color = COLORS.filter(([, re]) => re.test(f));
  if (color.length === 1) slots.highlight_style = color[0][0];
  const book = f.match(WORKBOOK);
  if (book) {
    const at = book.index + book[0].length - book[1].length;
    slots.workbook = text.slice(folded.map[at], folded.map[at + book[1].length - 1] + 1);
  }
  const sheet = f.match(/(?:ورقه|sheet)\s+["«“]([^"»”]+)["»”]/);
  if (sheet) {
    const at = sheet.index + sheet[0].length - 1 - sheet[1].length;
    slots.worksheet = text.slice(folded.map[at], folded.map[at + sheet[1].length - 1] + 1);
  }
  return slots;
}

function nameSlot(text, folded, allowChange) {
  NAME_MARK.lastIndex = 0;
  let m = NAME_MARK.exec(folded.text);
  if (!m && allowChange) m = folded.text.match(CHANGE_NAME);
  if (!m) return undefined;
  return literalAfter(text, folded, m.index + m[0].length) || undefined;
}

/**
 * @param {string} text
 * @param {{goal?:string,missing?:string}|null} active the pending task, if any
 */
function parse(text, active = null) {
  const raw = String(text || '').trim();
  const folded = fold(raw);
  const bare = norm(raw).replace(/[.!؟?،,]+$/g, '').replace(/[،,]/g, '').trim();
  if (!bare) return { kind: 'unknown', slots: {} };
  for (const [kind, re] of CONTROL) if (re.test(bare)) return { kind, slots: {} };
  if (NEGATED.test(folded.text)) return { kind: active ? 'cancel' : 'unknown', slots: {} };

  const isCreate = CREATE.test(folded.text) && FOLDER.test(folded.text);
  if (isCreate && !REJECT.test(folded.text)) {
    const chrome = CHROME.test(folded.text), practice = PRACTICE.test(folded.text);
    return {
      kind: 'new', goal: 'create_folder',
      app: practice ? 'practice-board' : chrome ? 'chrome-bookmarks' : undefined,
      slots: compact({ folder_name: nameSlot(raw, folded, false) })
    };
  }

  const slots = excelSlots(raw, folded);
  if (HIGHLIGHT.test(folded.text) && (SHEETISH.test(folded.text) || slots.target_range || slots.workbook) &&
      !(active && REJECT.test(folded.text))) {
    return { kind: 'new', goal: 'highlight_greater_than', app: 'excel', slots };
  }

  if (active) {
    if (active.goal === 'create_folder') {
      const name = nameSlot(raw, folded, true) || correction(raw, folded);
      if (name) return { kind: 'modify', slots: { folder_name: name } };
      if (active.missing === 'folder_name' && !REJECT.test(folded.text)) {
        return { kind: 'modify', slots: { folder_name: literalAfter(raw, folded, 0) } };
      }
    } else if (active.goal === 'highlight_greater_than') {
      if (active.missing === 'threshold' && slots.threshold === undefined && /^-?\d[\d,]*(?:\.\d+)?$/.test(bare)) {
        slots.threshold = Number(bare.replace(/,/g, ''));
      }
      if (active.missing === 'worksheet' && !slots.worksheet) slots.worksheet = raw;
      if (Object.keys(slots).length) return { kind: 'modify', slots };
    }
  }
  return { kind: 'unknown', slots: {} };
}

// "لا، مصادري" / "no, Résumé 2": a rejection followed by just a short value.
function correction(raw, folded) {
  const m = folded.text.match(/^(?:لا|no)[\s]*[،,]\s*/);
  if (!m) return undefined;
  const value = literalAfter(raw, folded, m[0].length);
  return value && value.split(/\s+/).length <= 3 ? value : undefined;
}

const compact = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined));

module.exports = { parse };
