'use strict';
// Text -> a typed request. Nothing here runs anything. Literal text is cut from the
// original string, so spelling and punctuation are never altered.
const { fold } = require('../core/text');

const POLITE = '(?:(?:لو سمحت[يو]?|من فضلك|ممكن|تكفي[ن]?|طيب|يلا|اوكي|الحين|هلا|(?:يا )?سكاي ?[قج]لايد|تقدر(?:ي|ين)?|please|can you|could you|ok|okay|(?:hey )?skyglide)[\\s،,]*)*';
const WANT = '(?:(?:ابي|ابغي|ابغا|اريد|ودي)(?:ك|كي)? )?';
const OPEN = new RegExp(`^\\s*${POLITE}${WANT}(?:و)?(?:ا?فتحي?|افتحيلي|افتحلي|تفتح(?:ي|ين|يلي|لي)?|شغلي?|شغليلي|تشغل(?:ي|ين)?|open|launch)(?: لي)?(?: up)?(?=\\s|$)`);
const ACTION = /(?:^|[\s،,])(?:(?:ثم|and then|and|then)\s+)?(?:و)?(اكتبي?|ارسمي?|write|type|compose|draw)(?=[\s:]|$)/;
const START_ACTION = new RegExp(`^\\s*${POLITE}`);
const IN_WORD = /[\s،,]+(?:(?:في|داخل|علي) (?:برنامج )?(?:مايكروسوفت )?(?:ال)?(?:وورد|ورد)|(?:in|into|on) (?:microsoft |ms )?word)[\s.!؟?]*$/;
const NEGATED = /(?:^|\s)(?:لا ت(?:فتح|فتحي|شغل|شغلي|كتب|كتبي|رسم|رسمي|بحث|بحثي|دور|دوري)|(?:do not|don't|never) (?:open|launch|write|type|draw|search))/;

// Search: «ابحثي في كروم عن …», «افتحي كروم وابحثي عن …», «ابحثي في جهازي عن ملف …».
const SEARCH_VERB = '(?:ا?بحثي?|تبحث(?:ي|ين)?|(?:دوري?|فتشي?)(?= (?:علي|عن|لي|في) )|search(?: for)?|look for|google)';
const SEARCH = new RegExp(`^\\s*${POLITE}${WANT}(?:(?:و)?(?:ا?فتحي?|شغلي?|open)(?: لي)? (.{1,40}?)(?: و| ثم | and then | and ))?(?:و)?(${SEARCH_VERB})(?=\\s|$)`);
const WEB_PLACE = '(?:(?:في|علي|ب) ?(?:(?:ال)?(?:متصفح|نت|انترنت|ويب)|(?:(?:جوجل|قوقل|غوغل) )?(?:ال)?(?:كروم|chrome)|(?:ال)?(?:جوجل|قوقل|غوغل)|google)|(?:in|on) (?:the web|the internet|chrome|google chrome|the browser)|online)';
const LOCAL_PLACE = '(?:(?:في|علي|داخل) (?:جهازي|الجهاز|كمبيوتري|الكمبيوتر|اللابتوب|لابتوبي|حاسوبي|ملفاتي|الملفات|سطح المكتب|المستندات|التنزيلات)|(?:on|in) (?:my |this |the )?(?:computer|pc|laptop|files|device))';
const FILE_WORD = /^(?:ال)?(?:ملف|مستند)(?:(?: باسم| اسمه)? |$)|^(?:the |a )?file(?: named| called)? /;
/** An answer to «where should I search?». */
function searchPlace(text) {
  const f = fold(String(text || '').trim()).text.replace(/[\s،,.!؟?]+$/, '').trim();
  if (new RegExp(`^(?:${WEB_PLACE}|(?:ال)?(?:كروم|متصفح|نت|انترنت|جوجل|قوقل|chrome|web))$`).test(f)) return 'web';
  if (new RegExp(`^(?:${LOCAL_PLACE}|جهازي|الجهاز|ملفاتي|الملفات|computer|files)$`).test(f)) return 'local';
  return null;
}

function searchRoute(f, map, raw) {
  const m = SEARCH.exec(f);
  if (!m) return null;
  let scope = null;
  if (m[1]) {
    const opened = canonicalApp(m[1].trim());
    if (opened === 'google chrome' || /^(?:ال)?متصفح$/.test(m[1].trim())) scope = 'web';
    else if (opened === 'file explorer') scope = 'local';
    else return null;
  }
  if (m[2] === 'google') scope = 'web';
  let from = m.index + m[0].length, to = f.length;
  const rest = () => f.slice(from, to);
  const skip = (pattern) => { const x = new RegExp(`^\\s*(?:${pattern})(?=\\s|$)`).exec(rest()); if (x) from += x[0].length; return !!x; };
  const chop = (pattern) => { const x = new RegExp(`(?:^|\\s)(?:${pattern})$`).exec(rest()); if (x) to = from + x.index; return !!x; };
  const tidy = () => { to -= rest().length - rest().replace(/[\s،,.!؟?]+$/, '').length; };
  tidy();
  const courtesy = COURTESY.exec(rest());
  if (courtesy) to -= courtesy[0].length;
  for (let again = true; again;) {
    again = skip('لي|me');
    if (skip('(?:google|chrome|the web)(?= for )')) { scope = 'web'; again = true; }
    if (skip(WEB_PLACE) || chop(WEB_PLACE)) { scope = 'web'; again = true; }
    if (skip(LOCAL_PLACE) || chop(LOCAL_PLACE)) { scope = 'local'; again = true; }
    if (skip('عن|علي|for|about')) again = true;
    tidy();
  }
  const file = FILE_WORD.exec(rest().replace(/^\s+/, ''));
  if (file && scope !== 'web') {
    scope = 'local';
    from += rest().length - rest().replace(/^\s+/, '').length + file[0].length;
  }
  const query = literalText(raw.slice(map[from], map[Math.max(from, to)])).trim();
  return { app: scope === 'local' ? 'files' : 'google chrome', verb: 'search', scope, query };
}
// Requests that belong to taught skills. Checked only before the write/draw verb.
const LEARNED = /(?:مجلد|فولدر|folder|مفضله|مفضلتي|بوكمارك|bookmark|ميز|ظلل|highlight|اكبر من|greater than|conditional|\.(?:xlsx|xls|csv)(?:\s|$))/;
const COMPOSE = /^(?:(?:لي|me)\s+)?(?:(?:a|an|the)\s+)?(?:(?:short|little)\s+)?(قصيده|شعر|ابيات|رساله|مقال|قصه|فقره|خاطره|poem|poetry|letter|story|essay|paragraph)(?=\s|$|[،,.!؟?:])/;
const HEART = /(?:^|\s)(?:ال)?(?:قلب|قلبا|heart)(?=\s|$|[،,.!؟?])/;
const QUOTES = { '"': '"', '«': '»', '“': '”', "'": "'", '‘': '’' };

/** Spoken names for common apps, mapped to the names Windows lists them under. */
const ALIASES = {
  word: ['ورد', 'وورد', 'الورد', 'الوورد', 'word', 'microsoft word', 'ms word', 'مايكروسوفت وورد', 'مايكروسوفت ورد'],
  paint: ['الرسام', 'رسام', 'paint', 'ms paint', 'microsoft paint', 'بينت', 'البينت'],
  notepad: ['المفكره', 'مفكره', 'notepad', 'نوت باد', 'نوتباد', 'المذكره'],
  calculator: ['الحاسبه', 'حاسبه', 'الاله الحاسبه', 'calculator', 'calc'],
  excel: ['اكسل', 'الاكسل', 'excel', 'microsoft excel'],
  powerpoint: ['باوربوينت', 'بوربوينت', 'العروض التقديميه', 'powerpoint', 'microsoft powerpoint'],
  'google chrome': ['كروم', 'كرووم', 'غوغل كروم', 'قوقل', 'جوجل', 'غوغل', 'جوجل كروم', 'قوقل كروم', 'chrome', 'google chrome'],
  'microsoft edge': ['ايدج', 'edge', 'microsoft edge'],
  settings: ['الاعدادات', 'اعدادات', 'settings'],
  'file explorer': ['مستكشف الملفات', 'الملفات', 'windows explorer', 'file explorer', 'explorer'],
  'snipping tool': ['اداه القص', 'snipping tool'],
  camera: ['الكاميرا', 'كاميرا', 'camera'],
  photos: ['الصور', 'photos'],
  'microsoft store': ['المتجر', 'متجر مايكروسوفت', 'مايكروسوفت ستور', 'ستور', 'microsoft store', 'store'],
  whatsapp: ['واتساب', 'واتس اب', 'الواتس اب', 'واتس', 'whatsapp'],
  spotify: ['سبوتيفاي', 'سبوتفاي', 'spotify'],
  telegram: ['تيليجرام', 'تليجرام', 'تلجرام', 'تيليغرام', 'telegram'],
  calendar: ['التقويم', 'تقويم', 'الرزنامه', 'calendar'],
  clock: ['الساعه', 'ساعه', 'المنبه', 'clock'],
  'microsoft teams': ['تيمز', 'مايكروسوفت تيمز', 'teams', 'microsoft teams'],
  outlook: ['اوتلوك', 'outlook'],
  zoom: ['زوم', 'zoom'],
  discord: ['ديسكورد', 'دسكورد', 'discord'],
  'visual studio code': ['في اس كود', 'فيجوال ستوديو كود', 'vs code', 'visual studio code']
};
function canonicalApp(phrase) {
  const p = phrase.replace(/^(?:(?:يا|برنامج|تطبيق|متصفح|the)\s+)+/, '').replace(/\s+(?:app|application)$/, '').trim();
  // Arabic speech recognition can separate the article from a Latin app name (الـ Word).
  const name = p.replace(/^ال\s+(?=[a-z])/, '');
  const bare = name.replace(/^ال(?=\S{3})/, '');
  return Object.keys(ALIASES).find((k) => ALIASES[k].includes(name) || ALIASES[k].includes(bare)) || p;
}

/** Courtesy words after an app name. Only the app name is trimmed, never text to be written. */
const COURTESY = /(?:[\s،,]+(?:لو سمحت[يو]?|من فضلك|الله يعافيك|تكفي[ن]?|الحين|الان|بسرعه|please|now))+$/;

function literalText(original) {
  let v = original.replace(/^[\s:،,]+/, '').replace(/^(?:لي|me)\s+/i, '').replace(/^[\s:،,]+/, '').trim();
  const close = QUOTES[v[0]];
  const end = close ? v.lastIndexOf(close) : -1;
  return end > 0 && /^[\s.!؟?]*$/.test(v.slice(end + 1)) ? v.slice(1, end) : v;
}

/** @returns null when this is not a direct desktop request. */
function route(text) {
  const raw = String(text || '').trim();
  const { text: f, map } = fold(raw);
  if (!f || NEGATED.test(f)) return null;
  const search = searchRoute(f, map, raw);
  if (search) return search;
  const opened = OPEN.exec(f);
  const action = ACTION.exec(f);
  const verbAt = action ? action.index + action[0].length - action[1].length : -1;
  const verb = !action ? null : /ارسم|draw/.test(action[1]) ? 'draw' : 'write';

  let app = null, end = raw.length;
  if (opened) {
    const head = f.slice(opened[0].length, action ? action.index : f.length);
    if (LEARNED.test(head)) return null;
    app = canonicalApp(head.replace(/[\s،,.!؟?]+$/, '').replace(/\s+(?:و|ثم|and|then)$/, '').replace(COURTESY, '').trim());
    if (!app) return null;
  } else {
    // Without "open", only a drawing of a heart, or writing that names Word, is direct.
    if (!action || verbAt !== START_ACTION.exec(f)[0].length + (f[START_ACTION.exec(f)[0].length] === 'و' ? 1 : 0)) return null;
    if (verb === 'draw') app = 'paint';
    else {
      const inWord = IN_WORD.exec(f);
      if (!inWord) return null;
      app = 'word';
      end = map[inWord.index];
    }
  }
  if (!verb) return { app, verb: null };

  const after = verbAt + action[1].length;
  const rest = f.slice(after).replace(/^[\s:،,]+/, '');
  if (verb === 'draw') return { app, verb, subject: HEART.test(rest) ? 'heart' : null };

  const original = raw.slice(map[after], end);
  const compose = !QUOTES[rest[0]] && !/^[\s]*:/.test(f.slice(after)) && COMPOSE.exec(rest);
  const lang = /[\u0600-\u06FF]/.test(original) || /[\u0600-\u06FF]/.test(raw) ? 'ar' : 'en';
  if (compose) {
    const poem = /قصيده|شعر|ابيات|poem|poetry/.test(compose[1]);
    return { app, verb, compose: poem ? 'poem' : 'text', request: literalText(original), lang };
  }
  const literal = literalText(original);
  return literal ? { app, verb, literal, lang } : null;
}

module.exports = { route, searchPlace, canonicalApp, ALIASES };
