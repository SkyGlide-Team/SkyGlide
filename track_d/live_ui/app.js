import { PrivacyGate } from "./privacy_gate.js";

const start = document.querySelector("#start");
const inputStart = document.querySelector("#input-start");
const stop = document.querySelector("#stop");
const cloudConsent = document.querySelector("#cloud-consent");
const screen = document.querySelector("#screen");
const screenGate = document.querySelector("#screen-gate");
const chooseWindow = document.querySelector("#choose-window");
const confirmScreen = document.querySelector("#confirm-screen");
const revokeScreen = document.querySelector("#revoke-screen");
const model = document.querySelector("#model");
const status = document.querySelector("#status");
const log = document.querySelector("#log");
const intents = document.querySelector("#intents");
const reply = document.querySelector("#reply");
const privacy = new PrivacyGate({
  rawPreview: document.querySelector("#raw-preview"),
  safeCanvas: document.createElement("canvas"), safePreview: document.querySelector("#safe-preview"),
  consent: document.querySelector("#screen-consent"), status: document.querySelector("#gate-status"),
  onCaptureEnded: () => {
    screen.checked = false; screenGate.hidden = true;
    if (starting || session || interactionId) void end();
  }
});
cloudConsent.addEventListener("change", () => {
  if (!cloudConsent.checked && (starting || session || interactionId)) void end();
});
screen.addEventListener("change", () => {
  screenGate.hidden = !screen.checked;
  if (!screen.checked) {
    privacy.revoke();
    if (starting || session || interactionId) void end();
  }
});
chooseWindow.addEventListener("click", async () => {
  try { await privacy.chooseWindow(); }
  catch (error) { document.querySelector("#gate-status").textContent = "تعذر اختيار النافذة: " + error.message; }
});
confirmScreen.addEventListener("click", () => {
  try { privacy.confirm(); }
  catch (error) { document.querySelector("#gate-status").textContent = error.message; }
});
revokeScreen.addEventListener("click", () => {
  privacy.revoke(); screen.checked = false; screenGate.hidden = true;
  if (starting || session || interactionId) void end();
});
document.querySelector("#screen-consent").addEventListener("change", event => {
  if (!event.target.checked && (starting || session || interactionId)) void end();
});
let starting = false;
let startEpoch = 0;
let session = null;
let media = null;
let interactionId = null;
let hostConnected = false;
let inputEpoch = null;
let inputPromise = null;
let inputGeneration = 0;
let lastUserText = null;
let voiceTimer = null;
let audioContext = null;
const transcripts = new Map();

function show(message) { status.textContent = message; }
function endTracks() {
  if (voiceTimer) clearInterval(voiceTimer); voiceTimer = null;
  if (audioContext) audioContext.close(); audioContext = null;
  if (media) for (const track of media.getTracks()) track.stop(); media = null;
  privacy.stop();
  screen.checked = false; screen.disabled = starting; screenGate.hidden = true;
  chooseWindow.disabled = starting; confirmScreen.disabled = starting;
}
function notifyInputStarted() {
  if (!interactionId) return;
  const generation = ++inputGeneration;
  const id = interactionId;
  lastUserText = null;
  transcripts.clear();
  inputEpoch = null;
  inputPromise = fetch("/input_started", {method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({interactionId})}).then(async response => {
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "input_start_failed");
      if (generation === inputGeneration && id === interactionId) inputEpoch = result.inputEpoch;
  }).catch(error => show("تعذر تسجيل بداية الكلام: "+error.message));
}
inputStart.addEventListener("click", notifyInputStarted);
async function handleFunctionCall(event, userText, generation) {
  let result;
  try {
    if (inputPromise) await inputPromise;
    if (!interactionId || generation !== inputGeneration) throw new Error("stale_user_input");
    const response = await fetch("/intent", {method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({interactionId,inputEpoch,userText,proposal:event.arguments})});
    result = await response.json();
    if (!response.ok) throw new Error(result.error || "invalid_intent");
    const msg = result.intentUpdate;
    intents.textContent += `${msg.update_type} · ${msg.skill_id} · ${JSON.stringify(msg.parameters)}\n`;
  } catch (error) {
    result = {status:"rejected",reason:error.message};
    const guidance = error.message === "missing_new_name" ? "قولي الاسم الجديد، مثل: سمّه مراجع." :
      error.message === "task_not_started" ? "ابدئي بطلب إنشاء مجلد جديد كاملًا." : "لم يُسجّل الطلب.";
    intents.textContent += `${guidance} [${/^[a-z_]{1,80}$/.test(error.message) ? error.message : "request_failed"}]\n`;
    show(guidance);
  }
  if (session && generation === inputGeneration) {
    await session.send({event_type:"function_result",call_id:event.call_id,name:event.name,
      is_error:result.status==="rejected",result:{status:result.status,reason:result.reason||""}}).catch(() => {});
  }
}
function watchInput(audio) {
  audioContext = new AudioContext();
  const analyser = audioContext.createAnalyser();
  analyser.fftSize = 1024;
  audioContext.createMediaStreamSource(audio).connect(analyser);
  const samples = new Float32Array(analyser.fftSize);
  let speaking = false, lastSound = 0;
  voiceTimer = setInterval(() => {
    analyser.getFloatTimeDomainData(samples);
    let energy = 0;
    for (const value of samples) energy += value * value;
    const loud = Math.sqrt(energy / samples.length) > 0.018;
    if (loud) lastSound = performance.now();
    if (loud && !speaking && interactionId) {
      speaking = true;
      notifyInputStarted();
    }
    if (speaking && performance.now() - lastSound > 600) speaking = false;
  }, 50);
}
let ending = false;
let closing = null;
function end() {
  if (closing) return closing;
  closing = closeSession().finally(() => { closing = null; });
  return closing;
}
async function closeSession() {
  ++startEpoch;
  ending = true;
  stop.disabled = true;
  inputStart.disabled = true;
  lastUserText = null; inputGeneration++; inputEpoch = null; transcripts.clear();
  // The trusted STOP request goes out before waiting for Gemini or its transport.
  const current = session; session = null;
  const id = interactionId;
  const stopRequest = id ? fetch("/stop", {method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({interactionId:id})}).then(async response=>({
      ok:response.ok, data:await response.json()})).catch(() => null) : Promise.resolve(null);
  endTracks(); reply.pause(); reply.srcObject = null;
  const outcome = await stopRequest;
  if (current) { try { await current.complete(); } catch { /* cloud leg may already be closed */ } }
  if (id && (!outcome || !outcome.ok)) {
    // Retain the interaction ID so STOP can be retried; never claim success.
    show("توقف الصوت محليًا، لكن إغلاق بوابة التنفيذ لم يتأكد. أعيدي الضغط على STOP.");
    stop.disabled=false; start.disabled=true;
  } else {
    interactionId=null;
    show(outcome?.data?.stop?.message || "أُغلقت جلسة العرض الصوتي؛ لا يوجد تنفيذ محلي متصل.");
    start.disabled=starting;
  }
  ending=false;
}
stop.addEventListener("click", end);
start.addEventListener("click", async () => {
  if (starting || ending || session || interactionId) return;
  starting = true;
  const epoch = ++startEpoch;
  const shareWindow = screen.checked;
  const active = () => epoch === startEpoch && cloudConsent.checked &&
    (!shareWindow || (screen.checked && privacy.ready && privacy.consent.checked));
  const requireActive = () => { if (!active()) throw new Error("consent_revoked"); };
  start.disabled = true;
  stop.disabled = false;
  screen.disabled = true;
  chooseWindow.disabled = true; confirmScreen.disabled = true;
  try {
    if (!cloudConsent.checked) throw new Error("وافقي على إرسال الصوت إلى Google أولًا");
    const {GoogleGenAI, InteractionWebRTCTransport} = await import("https://esm.sh/@google/genai@3.11.0");
    requireActive();
    show("بانتظار موافقتك على المايك...");
    const audio = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
    if (!active()) {
      audio.getTracks().forEach(track => track.stop());
      throw new Error("consent_revoked");
    }
    media = new MediaStream(audio.getAudioTracks());
    if (shareWindow) media.addTrack(privacy.filteredTrack());
    requireActive();
    const response = await fetch("/session", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({model:model.value,voiceConsent:true})});
    const credentials = await response.json();
    if (!response.ok) throw new Error(credentials.error || "تعذر بدء الجلسة");
    if (!active()) {
      if (closing) await closing;
      interactionId = credentials.interactionId;
      await end(); return;
    }
    interactionId = credentials.interactionId;
    hostConnected = credentials.hostConnected;
    if (hostConnected && shareWindow) { await end(); return; }
    const ai = new GoogleGenAI({apiKey:credentials.authToken,apiVersion:"v1beta"});
    const connected = await ai.interactions.connect(credentials.interactionId, {
      transport:new InteractionWebRTCTransport({mediaStream:media,audioElement:reply}),
      api_version:"v1beta"
    }, {timeout_ms:30000});
    if (!active()) {
      reply.pause(); reply.srcObject = null;
      if (closing) await closing;
      if (interactionId) await end();
      try { await connected.complete(); } catch { /* local tracks already stopped */ }
      reply.pause(); reply.srcObject = null;
      return;
    }
    session = connected;
    watchInput(audio);
    screen.disabled = true;
    chooseWindow.disabled = true; confirmScreen.disabled = true;
    inputStart.hidden = false;
    inputStart.disabled = false;
    stop.disabled = false; show("متصل · "+credentials.model+" · المايك يعمل"+(screen.checked?" · نافذة تجريبية مشتركة":"")+" · "+(hostConnected?"C متصل":"عرض تجريبي دون C"));
    (async () => {
      try {
        for await (const event of connected.receive()) {
          if (session !== connected || epoch !== startEpoch) break;
          if (event.event_type === "output.transcript.start") {
            if (event.source === "user") lastUserText = null;
            transcripts.set(event.transcript_id,{source:event.source||"model",parts:[],generation:inputGeneration});
          }
          else if (event.event_type === "output.transcript.delta" && event.transcription_type !== "interim" && event.text)
            transcripts.get(event.transcript_id)?.parts.push(event.text);
          else if (event.event_type === "output.transcript.stop") {
            const item=transcripts.get(event.transcript_id);
            if (item) {
              const utterance = item.parts.join("");
              log.textContent += `${item.source === "user" ? "أنت" : "SkyGlide"}: ${utterance}\n`;
              if (item.source === "user" && item.generation === inputGeneration) lastUserText = utterance;
              transcripts.delete(event.transcript_id);
            }
          } else if (event.event_type === "function_call" && event.name === "propose_user_intent") {
            const userText = lastUserText;
            lastUserText = null;
            void handleFunctionCall(event, userText, inputGeneration);
          } else if (event.event_type === "error") show("خطأ في جلسة Gemini");
        }
      } catch { if (session === connected) show("انقطع اتصال Gemini"); }
      finally { if (session === connected) await end(); }
    })();
  } catch (error) {
    const cancelled = epoch !== startEpoch;
    if (closing) await closing;
    if (!cancelled || interactionId) await end();
    if (!cancelled && !interactionId) show("لم تبدأ الجلسة: " + error.message);
  } finally {
    starting = false;
    if (!ending && !interactionId && !session) {
      start.disabled = false; stop.disabled = true;
      screen.disabled = false;
      chooseWindow.disabled = false; confirmScreen.disabled = false;
    }
  }
});
