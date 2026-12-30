'use strict';
// What the assistant may do by itself, what needs the user's word, and what it never does.
// These checks run in the app, on the real control, whatever the model says.
const { norm } = require('../core/text');

// Typing into these would run commands or change the system.
const FORBIDDEN_PROCESS = /^(?:powershell|powershell_ise|pwsh|cmd|conhost|openconsole|windowsterminal|wt|bash|mintty|wsl|regedit|mmc|taskmgr|msconfig|gpedit|consent|credentialuibroker|1password|bitwarden|keepass\w*|lastpass|logonui)$/i;
const FORBIDDEN_KEYS = /^(?:win\+(?:r|x|l)|ctrl\+shift\+esc|ctrl\+alt\+del(?:ete)?)$/;
const MESSENGER = /^(?:whatsapp\S*|telegram|discord|slack|ms-teams|teams|outlook|olk|signal|messenger|hxoutlook|thunderbird)$/i;

const EN = /\b(?:delete|remove|erase|discard|don.?t save|uninstall|format|reset|send|submit|post|publish|share|tweet|reply|pay|buy|purchase|checkout|check out|place (?:your )?order|order now|subscribe|transfer|confirm|sign out|log ?out|shut ?down|restart|empty recycle bin|replace|overwrite|accept|agree|allow|install)\b/;
const AR = /(?:^|\s)(?:ال|و)?(?:حذف|احذف|ازاله|مسح|تجاهل|عدم الحفظ|لا تحفظ|الغاء التثبيت|تهيئه|ارسال|ارسل|نشر|انشر|مشاركه|دفع|ادفع|شراء|اشتر|اشتري|اتمام الطلب|اشتراك|تحويل|تاكيد|تسجيل الخروج|ايقاف التشغيل|اعاده التشغيل|افراغ|استبدال|موافق علي الشروط|سماح|تثبيت)(?=\s|$)/;
const RISKY_DIALOG = /(?:confirm save as|replace or skip|delete file|delete folder|delete multiple|تاكيد الحفظ|حذف الملف|حذف المجلد)/;
// "Remove duplicates", "Format cells" and the like change a document that can be undone.
const HARMLESS = /\b(?:format (?:cells|painter|as table|text|picture|shape)|remove duplicates|find and replace|replace all|replace$|reset zoom)\b|^(?:format|replace|استبدال|share|مشاركه)$/;

function consequential(name) {
  const n = norm(name);
  return !!n && n.length < 80 && !HARMLESS.test(n) && (EN.test(n) || AR.test(n));
}

/** @returns {{verdict:'ok'|'confirm'|'deny', code?:string}} */
function judge(action, { element, window, desktop } = {}) {
  const process = window?.process || '';
  const acts = ['click', 'type', 'key', 'scroll', 'drag'].includes(action.type);
  if (acts && FORBIDDEN_PROCESS.test(process)) return { verdict: 'deny', code: 'window_not_allowed' };
  if (action.type === 'type' && /password/.test(element?.state || '')) return { verdict: 'deny', code: 'password_field' };
  if (action.type === 'key') {
    const keys = action.keys.toLowerCase().replace(/\s/g, '').replace('control', 'ctrl');
    if (FORBIDDEN_KEYS.test(keys)) return { verdict: 'deny', code: 'keys_not_allowed' };
    const files = /^explorer$/i.test(process) || desktop;
    if (files && /(?:^|\+)(?:delete|del)$/.test(keys)) return { verdict: 'confirm', code: 'consequential' };
    if (MESSENGER.test(process) && /(?:^|\+)enter$/.test(keys) && !/shift/.test(keys)) return { verdict: 'confirm', code: 'consequential' };
    if (RISKY_DIALOG.test(norm(window?.title)) && /(?:^|\+)(?:enter|y|space)$/.test(keys)) return { verdict: 'confirm', code: 'consequential' };
  }
  if (action.type === 'type' && action.enter && MESSENGER.test(process)) return { verdict: 'confirm', code: 'consequential' };
  if (action.type === 'click') {
    const button = !element || !['Edit', 'Document', 'DataItem', 'Text', 'ListItem', 'TreeItem', 'TabItem'].includes(element.role);
    if (button && consequential(element?.name)) return { verdict: 'confirm', code: 'consequential' };
    if (RISKY_DIALOG.test(norm(window?.title)) && /^(?:yes|نعم|ok|موافق)/.test(norm(element?.name))) return { verdict: 'confirm', code: 'consequential' };
  }
  if (action.risk) return { verdict: 'confirm', code: 'flagged' };
  return { verdict: 'ok' };
}
module.exports = { judge, consequential, FORBIDDEN_PROCESS };
