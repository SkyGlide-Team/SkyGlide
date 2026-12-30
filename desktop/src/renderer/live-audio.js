'use strict';
/* global sky */

/** Shares one microphone stream with Gemini and keeps reply audio on a short playback schedule. */
function createLiveAudio(onEvent) {
  let active = null;

  function stopCapture() {
    const job = active;
    active = null;
    if (!job) return;
    clearInterval(job.playbackTimer);
    if (job.processor) job.processor.onaudioprocess = null;
    job.stream?.getTracks().forEach(track => track.stop());
    job.context.close().catch(() => {});
    job.output.close().catch(() => {});
  }

  async function stop() {
    stopCapture();
    await sky.invoke('live:stop');
  }

  function interruptPlayback(job) {
    job.queue.length = 0;
    for (const node of job.scheduled) node.stop();
    job.scheduled.clear();
    job.position = job.output.currentTime;
  }

  function schedule(job) {
    const context = job.output;
    while (job.queue.length && job.position < context.currentTime + 0.22) {
      const encoded = job.queue.shift();
      const binary = atob(encoded);
      const buffer = context.createBuffer(1, Math.floor(binary.length / 2), 24000);
      const samples = buffer.getChannelData(0);
      for (let i = 0; i < samples.length; i++) {
        const n = binary.charCodeAt(i * 2) | (binary.charCodeAt(i * 2 + 1) << 8);
        samples[i] = (n < 32768 ? n : n - 65536) / 32768;
      }
      const player = context.createBufferSource();
      player.buffer = buffer;
      player.connect(context.destination);
      job.position = Math.max(context.currentTime + 0.015, job.position);
      player.start(job.position);
      job.position += buffer.duration;
      job.scheduled.add(player);
      player.onended = () => job.scheduled.delete(player);
    }
  }

  const failure = (code) => Object.assign(new Error(code), { code });
  /** No step may wait forever: a stalled device looks exactly like a slow connection. */
  const within = (promise, ms, code) => { let timer; return Promise.race([promise, new Promise((_, no) => { timer = setTimeout(() => no(failure(code)), ms); })]).finally(() => clearTimeout(timer)); };
  const MIC = { NotAllowedError: 'mic_denied', SecurityError: 'mic_denied', NotFoundError: 'mic_missing', OverconstrainedError: 'mic_missing', NotReadableError: 'mic_busy', AbortError: 'mic_busy' };

  async function toggle() {
    if (active) { await stop(); return; }
    const context = new AudioContext({ sampleRate: 16000 });
    // Replies are 24 kHz. Playing them in the 16 kHz capture context would resample every chunk on its own.
    const output = new AudioContext({ sampleRate: 24000 });
    const job = active = { context, output, queue: [], scheduled: new Set(), position: 0, ready: false };
    onEvent({ type: 'state', phase: 'connecting', step: 'microphone' });
    try {
      await within(Promise.all([context.resume(), output.resume()]), 5000, 'audio_failed');
      const opening = navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }, video: false
      });
      // A microphone that opens after we gave up must not stay on.
      opening.then(stream => { if (active !== job) stream.getTracks().forEach(track => track.stop()); }, () => {});
      const stream = await within(opening, 10000, 'mic_timeout');
      if (active !== job) { stream.getTracks().forEach(track => track.stop()); return; }
      job.stream = stream;
      stream.getTracks().forEach(track => { track.onended = () => { if (active === job) { stop(); onEvent({ type: 'state', phase: 'error', code: 'mic_lost' }); } }; });
      const processor = job.processor = context.createScriptProcessor(1024, 1, 1);
      const silent = context.createGain();
      silent.gain.value = 0;
      context.createMediaStreamSource(stream).connect(processor);
      processor.connect(silent).connect(context.destination);
      processor.onaudioprocess = ({ inputBuffer }) => {
        if (active !== job || !job.ready) return;
        const input = inputBuffer.getChannelData(0);
        const pcm = new Uint8Array(input.length * 2);
        const view = new DataView(pcm.buffer);
        for (let i = 0; i < input.length; i++) view.setInt16(i * 2, Math.max(-1, Math.min(1, input[i])) * 32767, true);
        sky.invoke('live:audio', pcm).catch(() => {});
      };
      job.playbackTimer = setInterval(() => schedule(job), 35);
      onEvent({ type: 'state', phase: 'connecting', step: 'server' });
      const result = await within(sky.invoke('live:start'), 30000, 'live_timeout');
      if (active !== job) return;
      if (!result?.ok) { stopCapture(); onEvent({ type: 'state', phase: 'error', code: result?.code }); }
      else job.ready = true;
    } catch (error) {
      if (active === job) {
        await stop();
        onEvent({ type: 'state', phase: 'error', code: MIC[error.name] || (typeof error.code === 'string' && error.code) || 'mic_failed' });
      }
    }
  }

  sky.on('live-event', (event) => {
    const job = active;
    if (event.type === 'state') {
      if (event.phase === 'idle' || event.phase === 'error') stopCapture();
      if (job && event.phase === 'listening') job.ready = true;
      onEvent(event);
    } else if (job) {
      if (event.type === 'audio') {
        // About four minutes of backlog; the timer covers what is not due yet.
        if (job.queue.length < 1500) job.queue.push(event.data);
        schedule(job); // the first chunk starts now, not at the next tick
      } else if (event.type === 'barge') { interruptPlayback(job); onEvent(event); }
      else onEvent(event);
    }
  });

  return { toggle, stop, isActive: () => !!active, isSpeaking: () => !!active && (active.scheduled.size > 0 || active.queue.length > 0) };
}
