'use strict';
// Gemini may phrase an outcome but not invent one. Its words are compared with what the
// desktop engine actually reported; a claim that is early or contradicts it is not played.
const { norm } = require('../core/text');

const END = '(?=[\\s.,،!؟?:]|$)';
const FAILURE = new RegExp(`(?:^|\\s)(?:ما (?:تم\\S*|قدرت\\S*|اقدر|لقيت\\S*|حصلت\\S*|انفتح\\S*|انكتب\\S*|ضبط\\S*|عندي صلاحي\\S*|فيه? صلاحي\\S*)|(?:مو|مب|غير|ليس) (?:موجود|مثبت|متاح)\\S*|للاسف|فشل\\S*|تعذر\\S*|صلاحي\\S*|قدراتي|could ?n.t|cannot|can.t|failed|not (?:found|installed|done))${END}`, 'g');
const SUCCESS = new RegExp(`(?:^|\\s)و?(?:تم(?:ت)?|انفتح\\S*|فتحته?ا?|فتحت\\S*|مفتوح\\S*|انكتب\\S*|كتبت\\S*|رسمت\\S*|انرسم\\S*|شغلت\\S*|اشتغل\\S*|لقيت\\S*|بنجاح|صار\\S* (?:\\S+ )?(?:جاهز|ظاهر|مفتوح)\\S*|جاهز\\S* قدام\\S*|طلع\\S* قدام\\S*|is open|opened|success\\S*|done)${END}`);

// "What did you write?" is answered by naming past work, which is not a claim about the present request.
const QUESTION = /^(?:و?(?:وش|وشو|ايش|ويش|شنو|ماذا|ما هو|ما هي|كم|متى|وين|اين|ليش|لماذا|كيف|هل|مين|اي)|what|when|where|why|how|which|who|did|is|are)(?=\s|$)/;
const isQuestion = (text) => QUESTION.test(norm(text));

function claimOf(text) {
  const t = norm(text);
  const rest = t.replace(FAILURE, ' ');
  return { failure: rest !== t, success: SUCCESS.test(rest) };
}
/** @param {'pending'|'verified'|'failed'|'open'} expected what the desktop engine has reported so far */
function allowed(text, expected) {
  if (expected === 'open') return true;
  const { failure, success } = claimOf(text);
  if (expected === 'verified') return !failure;
  if (expected === 'failed') return !success;
  return !failure && !success;
}
module.exports = { allowed, claimOf, isQuestion };
