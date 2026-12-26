import assert from "node:assert/strict";
import {test} from "node:test";
import {PrivacyGate} from "../../track_d/live_ui/privacy_gate.js";

globalThis.HTMLMediaElement = {HAVE_METADATA: 1, HAVE_CURRENT_DATA: 2};
const deferred = () => { let resolve, reject; const promise = new Promise((a,b) => {resolve=a; reject=b;}); return {promise,resolve,reject}; };
const tick = () => new Promise(resolve => setImmediate(resolve));

class Track extends EventTarget {
  constructor(surface="window") { super(); this.surface=surface; this.readyState="live"; this.stops=0; }
  getSettings() { return {displaySurface:this.surface}; }
  stop() { this.stops++; this.readyState="ended"; }
  finish() { this.readyState="ended"; this.dispatchEvent(new Event("ended")); }
}
function stream(surface) {
  const track=new Track(surface);
  return {track, getVideoTracks:()=>[track],getTracks:()=>[track]};
}
function lab(t,{metadata=true,play=()=>Promise.resolve()}={}) {
  const painted=[], filtered=[], requests=[];
  const consent=Object.assign(new EventTarget(),{checked:false});
  const preview=Object.assign(new EventTarget(),{readyState:metadata?2:0,videoWidth:100,videoHeight:100,srcObject:null,play});
  const safePreview={srcObject:null}, status={textContent:""};
  let ended=0;
  const gate=new PrivacyGate({rawPreview:preview,safePreview,status,consent,onCaptureEnded:()=>ended++,
    safeCanvas:{width:100,height:100,getContext:()=>({fillRect(){painted.push("black")},drawImage(){painted.push("window")}}),
      captureStream(){const s=stream(); filtered.push(s); return s;}}});
  Object.defineProperty(globalThis,"navigator",{configurable:true,value:{mediaDevices:{getDisplayMedia(){const d=deferred();requests.push(d);return d.promise;}}}});
  t.after(()=>gate.stop());
  return {gate,consent,preview,safePreview,status,painted,filtered,requests,ended:()=>ended};
}
async function select(l,raw=stream()) {
  const p=l.gate.chooseWindow(); l.requests.at(-1).resolve(raw);
  assert.equal(await p,true); return raw;
}
function assertClosed(l) {
  assert.equal(l.gate.raw,null); assert.equal(l.gate.filtered,null);
  assert.equal(l.gate.timer,null); assert.equal(l.gate.ready,false);
  assert.equal(l.consent.checked,false); assert.equal(l.preview.srcObject,null);
  assert.equal(l.safePreview.srcObject,null); assert.equal(l.painted.at(-1),"black");
  assert.throws(()=>l.gate.filteredTrack());
}
test("window frames stay black until explicit consent; both tracks terminate on revoke",async t=>{
  const l=lab(t), raw=await select(l);
  assert.equal(l.painted.at(-1),"black"); assert.throws(()=>l.gate.confirm());
  l.consent.checked=true; l.gate.confirm();
  assert.equal(l.painted.at(-1),"window"); assert.equal(l.gate.filteredTrack(),l.filtered[0].track);
  l.consent.checked=false; l.consent.dispatchEvent(new Event("change"));
  assertClosed(l); assert.equal(raw.track.stops,1); assert.equal(l.filtered[0].track.stops,1);
});
test("revoke while OS window picker is pending closes late stream",async t=>{
  const l=lab(t), raw=stream(), p=l.gate.chooseWindow();
  l.gate.revoke(); l.requests[0].resolve(raw);
  assert.equal(await p,false); assertClosed(l); assert.equal(raw.track.stops,1); assert.equal(l.filtered.length,0);
});
test("revoke during metadata wait settles immediately and ignores late metadata",async t=>{
  const l=lab(t,{metadata:false}), raw=stream(), p=l.gate.chooseWindow();
  l.requests[0].resolve(raw); await tick(); assert.equal(l.preview.srcObject,raw);
  l.gate.revoke(); assert.equal(await p,false);
  l.preview.dispatchEvent(new Event("loadedmetadata")); assertClosed(l); assert.equal(raw.track.stops,1);
});
test("revoke during play does not recreate preview, capture or timer",async t=>{
  const d=deferred(), l=lab(t,{play:()=>d.promise}),raw=stream(),p=l.gate.chooseWindow();
  l.requests[0].resolve(raw); await tick(); l.gate.revoke(); d.resolve();
  assert.equal(await p,false); assertClosed(l); assert.equal(l.filtered.length,0); assert.equal(raw.track.stops,1);
});
test("late failure of an abandoned picker cannot reset a newer approved stream",async t=>{
  const l=lab(t), old=l.gate.chooseWindow(), raw=await select(l);
  l.consent.checked=true; l.gate.confirm(); l.requests[0].reject(new Error("cancelled"));
  assert.equal(await old,false); assert.equal(l.gate.raw,raw); assert.equal(l.gate.ready,true);
});
test("late stream from an older picker is discarded without changing newer selection",async t=>{
  const l=lab(t), old=l.gate.chooseWindow(), raw=await select(l), stale=stream();
  l.requests[0].resolve(stale); assert.equal(await old,false); assert.equal(stale.track.stops,1);
  assert.equal(l.gate.raw,raw); assert.equal(raw.track.stops,0);
});
test("full screen is rejected and stopped",async t=>{
  const l=lab(t),raw=stream("monitor"),p=l.gate.chooseWindow(); l.requests[0].resolve(raw);
  await assert.rejects(p); assertClosed(l); assert.equal(raw.track.stops,1);
});
test("browser ending current capture revokes both tracks and notifies app exactly once",async t=>{
  const l=lab(t),raw=await select(l); l.consent.checked=true;l.gate.confirm();
  raw.track.finish(); assertClosed(l); assert.equal(l.ended(),1); assert.equal(l.filtered[0].track.stops,1);
  raw.track.finish(); assert.equal(l.ended(),1);
});
test("old ended event cannot revoke a newer capture",async t=>{
  const l=lab(t),old=await select(l),raw=await select(l);
  old.track.finish(); assert.equal(l.gate.raw,raw);assert.equal(l.ended(),0);
});
