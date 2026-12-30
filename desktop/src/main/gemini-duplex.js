'use strict';

const LIVE_URL = 'wss://generativelanguage.googleapis.com/v1beta/interactions/live';
const SILENCE = Buffer.alloc(3200).toString('base64');
const TOOL = {
  type: 'function',
  name: 'desktop_command',
  description: 'Pass an explicit user request to the local SkyGlide desktop. Use for actions, including Stop. Wait for the result before claiming an action succeeded.',
  parameters: {
    type: 'object',
    properties: { text: { type: 'string', description: 'The user’s desktop command in their language, preserving literal names and text.' } },
    required: ['text']
  }
};

/** In English on purpose: measured tool use and truthful results were reliable with this wording. */
const instruction = (lang, history = []) => `You are SkyGlide, a ${lang === 'ar' ? 'Saudi woman' : 'woman'} who operates this Windows computer. Speak only ${lang === 'ar' ? 'Saudi Arabic (never Egyptian), feminine first person' : 'English'}, one short sentence at a time.
RULE 1: whenever the user asks for anything on this computer (open, click, go back, write, format, calculate, draw, search, organize files, change or undo what was just done, answer a question you asked, approve, continue or stop), you MUST call the function desktop_command immediately with their words, before saying anything about the outcome. You can do anything through it. Never say you cannot.
RULE 2: you know nothing about the outcome until desktop_command returns. Until then say only one short acknowledgement and stay silent.
RULE 3: when it returns, say the meaning of its "message" once. If its status is "question", ask the user exactly that. If its status is "failed", say it was not done and why. If its status is "interrupted", the user has just spoken again: say nothing about it. Never add file names, places or details that are not in it.${history.length ? `\nThe connection was renewed. The conversation so far, for context only; do not repeat it or act on it again:\n${history.map((h) => `${h.speaker}: ${h.text}`).join('\n')}` : ''}`;

class GeminiDuplex {
  constructor({ key, model = 'gemini-live-1', lang = 'ar', voice = 'Sulafat', emit, command, allow = () => true, history = [], url = LIVE_URL, timeout = 15000, Socket = WebSocket }) {
    Object.assign(this, { key, model, lang, voice, emit, command, allow, history, url, timeout, Socket });
    this.transcripts = new Map();
    this.epoch = 0;
    this.lastInput = 0;
    this.ready = false;
    this.muted = false;
  }

  start() {
    if (this.socket) throw new Error('live_already_running');
    const socket = this.socket = new this.Socket(this.url, { headers: { 'x-goog-api-key': this.key } });
    socket.binaryType = 'arraybuffer';

    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => fail('live_timeout'), this.timeout);
      this.abandon = () => { clearTimeout(timer); reject(Object.assign(new Error('Cancelled'), { code: 'live_closed' })); };
      const fail = (code) => {
        clearTimeout(timer);
        reject(Object.assign(new Error('Could not open Gemini Live'), { code }));
        this.close();
      };

      socket.addEventListener('open', () => {
        this.send({
          event_type: 'interaction.create',
          model: this.model,
          store: false,
          system_instruction: instruction(this.lang, this.history),
          generation_config: {
            thinking_level: 'low',
            speech_config: [{ voice: this.voice, language: this.lang === 'ar' ? 'ar-SA' : 'en-US' }],
            audio_config: { input_stream: 'audio/pcm;rate=16000' }
          },
          tools: [TOOL]
        });
      });
      socket.addEventListener('message', (message) => {
        if (socket !== this.socket) return;
        let event;
        try { event = JSON.parse(typeof message.data === 'string' ? message.data : Buffer.from(message.data).toString('utf8')); } catch { return; }
        if (event.event_type === 'interaction.created' || event.event_type === 'interaction.connected') {
          clearTimeout(timer);
          this.ready = true;
          this.lastInput = Date.now();
          this.keepalive = setInterval(() => {
            // A network that died silently shows up as audio that never leaves.
            if (this.socket.bufferedAmount > 262144) { this.close('live_connection'); return; }
            if (Date.now() - this.lastInput > 150) this.send({ event_type: 'input.audio.append', data: SILENCE });
          }, 100);
          this.emit({ type: 'ready' });
          resolve();
          return;
        }
        if (event.event_type === 'error') {
          const code = providerError(event.error);
          if (!this.ready) fail(code);
          else this.close(code);
          return;
        }
        this.receive(event);
      });
      socket.addEventListener('error', () => {
        if (!this.ready) fail('live_connection');
        else this.close('live_connection');
      });
      socket.addEventListener('close', (event) => {
        if (socket !== this.socket) return;
        const known = event?.reason ? providerError({ code: event.reason }) : 'live_provider';
        const code = known === 'live_provider' ? 'live_closed' : known;
        if (!this.ready) fail(code);
        else this.close(code);
      });
    });
  }

  send(event) {
    const socket = this.socket;
    if (socket?.readyState !== 1) return false;
    socket.send(JSON.stringify(event));
    return true;
  }

  audio(chunk) {
    if (!this.ready || this.socket.bufferedAmount > 262144) return;
    const buffer = Buffer.from(chunk);
    if (!buffer.length || buffer.length > 8192 || buffer.length % 2) return;
    this.lastInput = Date.now();
    this.send({ event_type: 'input.audio.append', data: buffer.toString('base64') });
  }

  /** Duplex models send one endless audio stream, so old speech is dropped until its next turn starts. */
  barge() {
    this.epoch++;
    this.muted = true;
    this.emit({ type: 'barge' });
  }

  receive(event) {
    const id = event.transcript_id;
    switch (event.event_type) {
      case 'output.audio.start':
        this.muted = false; // a new reply; Duplex sends this only once
        this.emit({ type: 'audio-start', stream: event.stream_id });
        break;
      case 'output.audio.append':
        if (!this.muted && typeof event.data === 'string' && event.data.length < 221000) {
          this.emit({ type: 'audio', data: event.data, stream: event.stream_id });
        }
        break;
      case 'output.transcript.start':
        if (event.source === 'model') this.muted = false;
        this.transcripts.set(id, { source: event.source, text: '', epoch: this.epoch });
        break;
      case 'output.transcript.delta': {
        if (typeof event.text !== 'string') break;
        const entry = this.transcripts.get(id) ?? { source: event.source, text: '' };
        if (event.transcription_type !== 'interim') {
          entry.text += event.text;
          this.transcripts.set(id, entry);
        }
        if (entry.source === 'model') {
          if (!entry.withheld && !this.allow(entry.text + (event.transcription_type === 'interim' ? event.text : ''))) {
            entry.withheld = true;
            this.transcripts.set(id, entry);
            this.muted = true;
            this.emit({ type: 'barge' });
          }
          if (entry.withheld) break;
        }
        this.emit({ type: 'caption', speaker: entry.source, text: event.transcription_type === 'interim' ? event.text : entry.text });
        break;
      }
      case 'output.transcript.stop': {
        const entry = this.transcripts.get(id);
        this.transcripts.delete(id);
        if (entry?.withheld) this.emit({ type: 'withheld', text: entry.text });
        else if (entry?.text) this.emit({ type: 'transcript', speaker: entry.source, text: entry.text, ...(entry.source === 'model' && entry.epoch !== undefined && entry.epoch !== this.epoch && { cut: true }) });
        break;
      }
      case 'output.interrupted':
        this.emit({ type: 'barge' }); // the server ended its own reply; the running request is unaffected
        break;
      case 'function_call':
        this.call(event);
        break;
      case 'interaction.completed':
      case 'interaction.cancelled':
        this.close();
        break;
    }
  }

  async call(event) {
    if (event.name !== TOOL.name || typeof event.call_id !== 'string') return;
    this.emit({ type: 'tool', phase: 'called' });
    const epoch = this.epoch;
    const text = event.arguments?.text;
    let result;
    try {
      result = typeof text === 'string' && text.trim() && text.length <= 1500
        ? await this.command(text.trim(), () => this.ready && this.epoch === epoch)
        : { status: 'invalid_command' };
    } catch (error) {
      result = { status: 'blocked', code: error.code || 'action_failed' };
    }
    // End a pending tool turn after a barge-in without forwarding a stale success result.
    if (this.ready) {
      if (this.epoch !== epoch) result = { status: 'interrupted' };
      this.emit({ type: 'tool', phase: 'answered', code: result.code || result.status });
      this.send({
        event_type: 'function_result',
        call_id: event.call_id,
        name: TOOL.name,
        is_error: result.status === 'failed',
        result
      });
    }
  }

  close(code) {
    clearInterval(this.keepalive);
    const socket = this.socket;
    if (!socket) return;
    if (this.ready) this.send({ event_type: 'interaction.complete' });
    this.socket = null;
    if (!this.ready) this.abandon?.(); // a cancelled attempt ends now, not at its timeout
    this.ready = false;
    this.epoch++;
    this.transcripts.clear();
    if (socket.readyState < 2) socket.close();
    this.emit({ type: 'closed', code });
  }
}

function providerError(error) {
  const status = `${error?.code || ''} ${error?.status || ''}`;
  if (/quota|429|resource.exhausted|rate.limit|too.many.requests/i.test(status)) return 'live_quota';
  if (/401|unauthenticated|api.key/i.test(status)) return 'live_access';
  if (/403|permission/i.test(status)) return 'live_permission';
  if (/404|not.found/i.test(status)) return 'live_model';
  return 'live_provider';
}

module.exports = { GeminiDuplex };
