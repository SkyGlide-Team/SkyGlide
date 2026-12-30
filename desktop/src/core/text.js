'use strict';
// Matching works on a folded copy of the text. Literal values are always cut from
// the ORIGINAL string through the index map, so spelling is never altered.

const LETTERS = { 'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ة': 'ه', 'ؤ': 'و', 'ئ': 'ي' };
const DROP = /[\u064B-\u065F\u0670\u0640\u200B-\u200F\u202A-\u202E\u2066-\u2069]/;

function foldChar(ch) {
  if (DROP.test(ch)) return '';
  if (LETTERS[ch]) return LETTERS[ch];
  const code = ch.charCodeAt(0);
  if (code >= 0x0660 && code <= 0x0669) return String(code - 0x0660);
  if (code >= 0x06F0 && code <= 0x06F9) return String(code - 0x06F0);
  if (/\s/.test(ch)) return ' ';
  const lower = ch.toLowerCase();
  return lower.length === 1 ? lower : ch;
}

/** @returns {{text:string,map:number[]}} map[i] is the original index of folded char i */
function fold(input) {
  let text = '';
  const map = [];
  for (let i = 0; i < input.length; i++) {
    const c = foldChar(input[i]);
    if (c) { text += c; map.push(i); }
  }
  map.push(input.length);
  return { text, map };
}

const norm = (s) => fold(String(s || '')).text.replace(/\s+/g, ' ').trim();

const QUOTES = { '"': '"', '«': '»', '“': '”', "'": "'", '‘': '’', '”': '”' };

// Phrases that can follow a name but are not part of it. Quote the name to keep them literally.
const TRAILERS = new RegExp('(?:[\\s،,.]+(?:' + [
  'بنفس طريقتي', 'بنفس الطريقه(?: اللي علمتك(?: اياها)?)?', 'بطريقتي', 'علي طريقتي', 'مثل ما علمتك', 'زي ما علمتك',
  'لو سمحت', 'من فضلك', 'الله يعافيك', 'بالمفضله', 'في المفضله', 'بلوحه التدريب', 'في لوحه التدريب',
  'using my method', 'with my method', '(?:in |using )?the same way(?: i (?:showed|taught) you)?', 'my way',
  'like i (?:showed|taught) you', 'please', '(?:in|on|to) (?:my |the )?(?:chrome )?(?:bookmarks|favorites)(?: bar)?',
  '(?:in|on) the practice board'
].join('|') + '))[\\s.!?؟،,]*$');

/** Take the literal value that starts at folded index `start`. */
function literalAfter(original, folded, start) {
  let from = folded.map[Math.min(start, folded.map.length - 1)];
  while (from < original.length && /[\s:،,]/.test(original[from])) from++;
  const close = QUOTES[original[from]];
  if (close) {
    const end = original.indexOf(close, from + 1);
    if (end > from + 1) return original.slice(from + 1, end);
  }
  let value = original.slice(from);
  for (;;) {
    const f = fold(value);
    const m = f.text.match(TRAILERS);
    if (!m || m.index === 0) break;
    value = value.slice(0, f.map[m.index]);
  }
  // Remove sentence punctuation only at the very end.
  return value.replace(/[\s.!?؟،,؛;]+$/u, '');
}

module.exports = { fold, norm, literalAfter };
