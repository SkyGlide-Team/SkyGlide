'use strict';

const { SpeechActivity, joinWav } = require('./speech-activity');
const path = require('node:path');
const { parse } = require('../core/intent');
const { allowed, claimOf, isQuestion } = require('./claims');

const DONE = {
  word_write: ['تم بنجاح: النص مكتوب في مستند وورد جديد ومفتوح أمام المستخدم، ومحفوظ في مجلد سكاي قلايد.', 'Success: the text is in a new Word document, open on screen and saved in the SkyGlide folder.'],
  notepad_write: ['تم بنجاح: النص محفوظ في ملف جديد ومفتوح في المفكرة.', 'Success: the text is saved in a new file and open in Notepad.'],
  paint_heart: ['تم بنجاح: القلب مرسوم وظاهر الآن في الرسام.', 'Success: the heart is drawn and now showing in Paint.'],
  open_app: ['تم بنجاح: {app} مفتوح الحين.', 'Success: {app} is open.']
};
const FAILED = {
  app_not_found: ['ما لقيت هذا البرنامج على الجهاز.', 'That app is not installed on this computer.'],
  app_ambiguous: ['فيه أكثر من برنامج بهذا الاسم. اطلبي الاسم كاملاً.', 'Several apps have that name. Ask for the full name.'],
  app_not_allowed: ['هذا البرنامج ما ينفتح بالأوامر الصوتية.', 'That app cannot be opened by command.'],
  drawing_unsupported: ['الرسم المتاح حالياً هو القلب فقط.', 'Only a heart can be drawn for now.'],
  agent_act_off: ['ما عندي إذن أنفذ على جهازك. فعّله من زر الأذونات في الجزيرة.', 'I do not have permission to act on this computer. Turn it on with the permissions button.'],
  agent_sight_off: ['ما عندي إذن أشوف النافذة. فعّله من زر الأذونات في الجزيرة.', 'I do not have permission to see the window. Turn it on with the permissions button.'],
  agent_cloud_off: ['التنفيذ الذكي مو مفعّل. فعّله من زر الأذونات في الجزيرة.', 'Live execution is off. Turn it on with the permissions button.'],
  workbook_not_open: ['ما لقيت ملف الإكسل اللي تعلّمت عليه. افتحه وأعد الطلب.', 'The workbook this method was taught on was not found. Open it and ask again.'],
  workbook_ambiguous: ['فيه أكثر من ملف إكسل بنفس الاسم، فما كتبت في أي واحد. خلّي الصحيح مفتوح لحاله.', 'More than one workbook has that name, so nothing was written. Leave only the right one open.'],
  worksheet_not_found: ['ما لقيت ورقة العمل المطلوبة في الملف.', 'The sheet is not in the workbook.'],
  excel_busy: ['إكسل مشغول بتعديل خلية أو نافذة مفتوحة. أغلقها وأعد الطلب.', 'Excel is busy with an open edit or dialog. Close it and ask again.'],
  cell_refused: ['إكسل ما قبل القيمة في الخلية.', 'Excel did not accept the value in that cell.'],
  unknown_request: ['ما فهمت الطلب، وما تنفذ شيء.', 'The request was not understood. Nothing was run.'],
  no_skill: ['هذا الطلب يحتاج مهارة محفوظة، وما فيه مهارة له.', 'This request needs a saved skill and there is none.'],
  action_unsupported: ['أقدر أفتح البرامج وأكتب وأرسم قلب فقط.', 'Only opening apps, writing and drawing a heart are supported.'],
  draw_unsupported_app: ['الرسم متاح في الرسام فقط.', 'Drawing works in Paint only.'],
  write_unsupported_app: ['الكتابة متاحة في وورد والمفكرة فقط.', 'Writing works in Word and Notepad only.'],
  generator_unavailable: ['ما قدرت أجهز النص لأن خدمة الكتابة ما ردت.', 'The writing service did not respond.'],
  search_target_unclear: ['تبغيني أبحث في كروم ولا في جهازك؟', 'Should I search in Chrome or on this computer?'],
  provider_error: ['ما قدرت أحول الصوت إلى نص بسبب خطأ في الاتصال.', 'The speech could not be transcribed because of a connection error.'],
  target_timeout: ['البرنامج ما استجاب في الوقت المحدد.', 'The app did not respond in time.'],
  word_failed: ['صار خطأ في وورد والمستند ما اكتمل.', 'Word reported an error and the document is not finished.'],
  open_failed: ['ما انفتح البرنامج.', 'The app did not open.'],
  launch_failed: ['ما انفتح البرنامج.', 'The app did not open.'],
  other: ['ما قدرت أنفذ الطلب، وما تم.', 'The request could not be carried out.']
};
// The words may have been misheard: worth one try with Gemini's own transcript of the same speech.
const MISHEARD = new Set(['unknown_request', 'app_not_found', 'app_ambiguous', 'action_unsupported', 'drawing_unsupported', 'draw_unsupported_app', 'write_unsupported_app']);
const failure = (code, lang) => ({ status: 'failed', code, message: (FAILED[code] || FAILED.other)[lang === 'ar' ? 0 : 1] });
const codeOf = (error) => (typeof error.code === 'string' ? error.code : 'provider_error');
const LOCAL_COVERS_MS = 4000; // Gemini's own transcript follows local speech within this time
const TRANSCRIPT_WAIT_MS = 2500; // a tool call can arrive before the transcript of the same words
const JOIN_MS = 3000; // a pause inside a sentence
const CALL_WAIT_MS = 8000; // how long Gemini may take to decide that a sentence is a request
const RETRY_MS = [500, 1000, 2000, 4000, 8000]; // then the conversation ends with the reason
const FATAL = new Set(['live_access', 'live_permission', 'live_quota', 'live_model']); // trying again cannot help
const STABLE_MS = 10000; // a connection that lasted this long earns a fresh set of retries

/** What Gemini may say about a task: one plain sentence. Technical detail and local paths stay here. */
function outcome(task, fallback, lang) {
  if (!task) return { status: fallback || 'ok' };
  const say = task.verification?.say?.[lang === 'ar' ? 'ar' : 'en'];
  if (say && ['verified', 'completed'].includes(task.state)) return { status: task.state, message: say };
  if (task.agent && task.state === 'clarify') return { status: 'question', message: task.message?.text || (lang === 'ar' ? 'أي طريقة أستخدم؟' : 'Which method should I use?') };
  if (task.agent && task.state === 'approval' && task.plan.workflow && task.plan.params?.length) {
    // The values are said back, because a misheard one is caught here and not after it is written.
    const ar = lang === 'ar', values = task.plan.params.map((p) => `${p.label ? `${p.label}: ` : ''}${task.plan.args[p.name]}`).join(ar ? '، ' : ', ');
    return { status: 'question', message: ar ? `أحتاج موافقتك على مهارة ${task.skillName} بالقيم ${values}. أنفذ؟` : `I need your approval for the skill ${task.skillName} with ${values}. Go ahead?` };
  }
  if (task.agent && task.state === 'approval') return { status: 'question', message: lang === 'ar' ? `أحتاج موافقتك على: ${task.plan.workflow ? task.skillName : task.plan.route}. أنفذ؟` : `I need your approval for: ${task.plan.workflow ? task.skillName : task.plan.route}. Go ahead?` };
  if (say && ['blocked', 'mismatch'].includes(task.state)) return { status: 'failed', code: task.verification.code, message: say };
  if (task.state === 'blocked') return failure(task.verification?.code || task.message?.code, lang);
  if (task.state === 'completed') return { status: 'requested', message: lang === 'ar' ? 'طلبت من ويندوز فتحه، لكن ما ظهرت نافذة جديدة. يمكن كان مفتوح.' : 'Windows was asked to open it, but no new window appeared. It may already be open.' };
  const done = task.state === 'verified' && DONE[task.directPlan?.kind];
  const file = done && task.verification?.output;
  return { status: task.state, ...(done && { message: done[lang === 'ar' ? 0 : 1].replace('{app}', task.directPlan.app) }), ...(file && { file: path.basename(file) }) };
}

/** Which claims fit a result. A finished search that found nothing reads as a failure, so its message decides. */
function expected({ status, message }) {
  if (status === 'failed') return 'failed';
  if (status !== 'verified') return status === 'running' || status === 'listening' ? 'pending' : 'open';
  const claim = claimOf(message || '');
  return claim.failure ? 'failed' : 'verified';
}

class LiveDesktop {
  constructor({ providers, tasks, settings, busy, send, onChange, consent = null, mayAct = () => true }) {
    Object.assign(this, { providers, tasks, settings, busy, send, onChange, consent, mayAct });
    this.state = { phase: 'idle' };
    this.resultWait = 11 * 60000; // longer than any task may take, so its real result is always spoken; Gemini keeps talking and listening while a call is open
    this.retryMs = RETRY_MS;
  }

  set(phase, code) {
    this.state = { phase, ...(code && { code }) };
    this.send({ type: 'state', ...this.state });
    this.onChange();
  }

  async start() {
    if (this.current) return { ok: true };
    if (this.busy()) return { ok: false, code: 'recording' };
    const provider = this.providers.status(this.settings().processing === 'cloud');
    if (!provider.liveAvailable) return { ok: false, code: 'no_provider' };
    // Streaming the microphone needs the same consent as press-to-talk.
    if (!(this.consent ? this.consent() : provider.enabled)) return { ok: false, code: this.consent ? 'voice_off' : 'cloud_off' };
    const job = { turn: 0, expect: 'open', retries: 0, history: [] };
    this.current = job;
    try {
      job.activity = new SpeechActivity({
        strict: () => this.tasks.task?.state === 'running',
        onStart: () => this.onset(job),
        onUtterance: (wav) => this.heard(job, wav)
      });
      this.set('connecting');
      await this.connect(job);
      if (this.current !== job) return { ok: false, code: 'live_closed' };
      this.set('listening');
      return { ok: true };
    } catch (error) {
      if (this.current !== job) return { ok: false, code: 'live_closed' };
      const code = await this.reason(error.code);
      if (this.current === job) this.stop(code);
      return { ok: false, code };
    }
  }

  /** A more useful reason than "could not connect", when the provider gives one. */
  async reason(code = 'live_connection') {
    if (!['live_connection', 'live_closed', 'live_timeout'].includes(code)) return code;
    return (await this.providers.diagnose?.().catch(() => null)) || code;
  }

  /** One Gemini socket. The conversation (job) and its microphone outlive it. */
  async connect(job) {
    let up = false; // until then, start() itself reports the failure
    const session = this.providers.createLive({
      lang: this.settings().lang, history: job.history,
      emit: (event) => {
        if (this.current !== job || job.session !== session) return;
        if (event.type === 'closed') { if (up) this.lost(job, event.code); }
        else if (event.type !== 'ready') {
          this.send(event);
          if (event.type === 'transcript') job.history = [...job.history, { speaker: event.speaker, text: event.text.slice(0, 300) }].slice(-10);
          if (event.type === 'transcript' && event.speaker === 'model' && !event.cut) job.replied = job.turn;
          if (event.type === 'transcript' && event.speaker === 'user') this.missed(job, event.text);
        }
      },
      allow: (text) => allowed(text, job.expect),
      command: (text, current) => this.toolResult(job, text, current)
    });
    job.session = session;
    await session.start();
    up = true;
    job.upAt = Date.now();
  }

  /** The socket dropped without the user asking. Keep listening locally and open another. */
  async lost(job, code) {
    if (FATAL.has(code)) { this.stop(code); return; }
    if (Date.now() - job.upAt > STABLE_MS) job.retries = 0;
    this.send({ type: 'barge' }); // the rest of a cut-off reply is never coming
    this.set('reconnecting');
    let reason = code || 'live_closed';
    while (job.retries < this.retryMs.length) {
      await new Promise((r) => setTimeout(r, this.retryMs[job.retries++]));
      if (this.current !== job) return;
      try {
        await this.connect(job);
        if (this.current !== job) { job.session.close(); return; }
        if (this.tasks.task?.state !== 'running') job.expect = 'open';
        this.set('listening');
        return;
      } catch (error) {
        if (this.current !== job) return;
        reason = error.code || 'live_connection';
        if (FATAL.has(reason)) break;
      }
    }
    reason = await this.reason(reason);
    if (this.current === job) this.stop(reason);
  }

  audio(bytes) {
    const job = this.current;
    // While reconnecting, local speech still stops a running task.
    if (!['listening', 'reconnecting'].includes(this.state.phase) || !ArrayBuffer.isView(bytes) || bytes.byteLength > 8192 || bytes.byteLength % 2) return;
    const pcm = Buffer.from(bytes);
    job.activity.push(pcm);
    job.session.audio(pcm);
  }

  onset(job) {
    job.localAt = Date.now();
    job.unheard = null;
    job.expect = 'pending';
    job.turn++;
    job.pending?.abort();
    job.resolve?.({ status: 'interrupted' });
    job.result = new Promise((resolve) => { job.resolve = resolve; });
    job.session.barge();
    job.taskAtOnset = this.tasks.task?.id;
    job.froze = this.tasks.freeze('input');
  }

  /** Gemini heard speech that was too quiet for the local detector. Stop at once; keep anything else for its tool call. */
  missed(job, text) {
    if (/\p{L}/u.test(text)) job.server = { text: text.trim(), turn: job.turn };
    // A question may be answered from the conversation. Once Gemini calls the desktop, only its result counts.
    if (isQuestion(text) && job.called !== job.turn && job.expect === 'pending') job.expect = 'open';
    const stop = parse(text).kind === 'stop';
    if (Date.now() - (job.localAt || 0) < LOCAL_COVERS_MS && !(stop && this.tasks.task?.state === 'running')) return;
    if (!stop) { job.unheard = text.trim(); return; }
    this.onset(job);
    this.perform(job, text.trim());
  }

  async heard(job, wav) {
    job.localAt = Date.now();
    // People pause inside a sentence. If the part before the pause was not acted on yet, this is the rest of it.
    const before = job.part && Date.now() - job.part.at < JOIN_MS + wav.length / 32 ? job.part.wav : null;
    const whole = before ? joinWav(before, wav) : wav;
    job.part = { wav: whole, at: Date.now() };
    return this.perform(job, null, whole, !!before);
  }

  /** Whether Gemini took the sentence as a request. Small talk is answered by voice and never looks at the screen. */
  async requested(job, turn, current) {
    if (this.tasks.liveBlocked?.() !== null || this.tasks.pending?.()) return true;
    const from = Date.now();
    while (current() && job.called !== turn) {
      const waited = Date.now() - from;
      if (job.replied === turn && waited > CALL_WAIT_MS / 2) return false;
      if (waited > CALL_WAIT_MS) return true; // Gemini said nothing at all: better to try than to ignore the user
      await new Promise((r) => setTimeout(r, 40));
    }
    return true;
  }

  async perform(job, known, wav, joined = false) {
    const turn = job.turn;
    const deliver = job.resolve;
    let delivered = false;
    // What Gemini may claim follows the same result it is given.
    const resolve = (result) => {
      if (delivered) return;
      delivered = true;
      if (turn === job.turn) job.expect = expected(result);
      deliver?.({ ...result, ...(job.words && { request: job.words }) });
    };
    const pending = job.pending = new AbortController();
    const current = () => this.current === job && turn === job.turn && !pending.signal.aborted;
    try {
      let text = known || await this.providers.transcribe(wav, { signal: pending.signal, commands: true });
      if (!current()) return;
      // "Write this… stop": the stop decides, whatever came before the pause.
      if (joined && text) { const last = text.trim().split(/\s+/).at(-1); if (parse(last).kind === 'stop') text = last; }
      if (!text) { job.part = null; this.tasks.resumeAfterNoise?.(); return; }
      // Noise can be transcribed as a command. Run one only if Gemini Live also heard words in this turn.
      if (!known && parse(text).kind !== 'stop' && !(await this.confirmed(job, turn, current))) {
        if (!current()) return;
        job.part = null;
        this.tasks.resumeAfterNoise?.();
        this.tasks.say('unknown_request');
        resolve(failure('unknown_request', this.settings().lang));
        return;
      }
      if (!current()) return;
      job.words = text;
      if (!known) this.send({ type: 'transcript', speaker: 'user', text });
      if (this.busy()) { resolve?.({ status: 'recording' }); return; }
      // The onset already stopped a direct task. Saying "stop" confirms it and needs nothing more.
      if (job.froze && parse(text).kind === 'stop' && this.tasks.task?.directPlan && this.tasks.task.id === job.taskAtOnset) {
        await this.tasks.loop;
        if (current()) resolve?.(outcome(this.tasks.task, null, this.settings().lang));
        return;
      }
      // Talking is one permission, acting on the computer is another. Stopping never needs one.
      if (!this.mayAct() && !['stop', 'cancel', 'pause'].includes(parse(text).kind)) { this.tasks.say('agent_act_off'); resolve(failure('agent_act_off', this.settings().lang)); return; }
      if (parse(text).kind === 'unknown' && !this.tasks.asksForMethod?.(text) && !(await this.requested(job, turn, current))) { job.part = null; resolve({ status: 'listening' }); return; }
      if (!current()) return;
      job.part = null;
      let accepted = await this.tasks.handleText(text, 'voice');
      if (!current()) return;
      if (!accepted.ok && !known && MISHEARD.has(accepted.code)) {
        if (job.server.text !== text) { job.words = job.server.text; accepted = await this.tasks.handleText(job.words, 'voice'); }
        if (!current()) return;
      }
      const task = this.tasks.task;
      if (!accepted.ok) { resolve?.(failure(accepted.code, this.settings().lang)); return; }
      if (task?.state === 'running' || task?.state === 'stopping') await this.tasks.loop;
      if (current()) resolve?.(outcome(this.tasks.task, accepted.code, this.settings().lang));
    } catch (error) {
      if (!current()) return;
      this.tasks.say(codeOf(error)); // also shown on the overlay
      resolve?.(failure(codeOf(error), this.settings().lang));
    } finally {
      if (current()) resolve?.({ status: 'listening' });
    }
  }

  async confirmed(job, turn, current) {
    const end = Date.now() + TRANSCRIPT_WAIT_MS;
    while (job.server?.turn !== turn && current() && Date.now() < end) await new Promise((r) => setTimeout(r, 50));
    return job.server?.turn === turn;
  }

  async toolResult(job, text, current) {
    if (this.current !== job || !current()) return { status: 'interrupted' };
    job.called = job.turn;
    if (job.result && job.answered !== job.turn && job.expect === 'open') job.expect = 'pending';
    // The desktop command comes from confirmed audio transcription, not model-supplied action arguments.
    // A spoken stop is also allowed to stop work early after the local onset has frozen it.
    // A late stop call must not reach a task that was requested after that stop.
    if (job.result && parse(text).kind === 'stop' && this.tasks.task?.id === job.taskAtOnset) await this.tasks.stop();
    // A result already given belongs to an earlier request. Wait briefly for the words behind this call.
    if (!job.result || job.answered === job.turn) {
      const turn = job.turn, end = Date.now() + TRANSCRIPT_WAIT_MS;
      while (!job.unheard && job.turn === turn && Date.now() < end && this.current === job) await new Promise((r) => setTimeout(r, 50));
      if (!job.unheard && job.turn === turn) return job.result ? { status: 'already_reported' } : failure('unknown_request', this.settings().lang);
    }
    if (job.unheard) {
      const said = job.unheard;
      this.onset(job);
      job.called = job.turn;
      this.perform(job, said);
      current = () => this.current === job;
    }
    job.answered = job.turn;
    let timer;
    try {
      const result = await Promise.race([job.result, new Promise((resolve) => {
        timer = setTimeout(() => resolve({ status: this.tasks.task?.state || 'listening' }), this.resultWait);
      })]);
      return current() ? result : { status: 'interrupted' };
    } finally { clearTimeout(timer); }
  }

  stop(code) {
    const job = this.current;
    this.current = null;
    job?.pending?.abort();
    job?.resolve?.({ status: 'interrupted' });
    job?.session?.close();
    if (job && this.tasks.task?.utterances?.at(-1)?.source === 'voice') this.tasks.freeze('input');
    this.set(code ? 'error' : 'idle', code);
    return { ok: true };
  }
}
module.exports = { LiveDesktop };
