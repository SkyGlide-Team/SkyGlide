import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const source=readFileSync('track_d/live_ui/app.js','utf8')
.replace('"./privacy_gate.js"',JSON.stringify(pathToFileURL(resolve('track_d/live_ui/privacy_gate.js')).href))
.replace('import("https://esm.sh/@google/genai@3.11.0")','globalThis.loadSDK()');
const deferred=()=>{let resolve;const promise=new Promise(r=>resolve=r);return {resolve,promise}};
const tick=()=>new Promise(r=>setImmediate(r));
for(const stage of ['microphone','session','connect']){
 let nodes=new Map(), mic=deferred(), creds=deferred(), conn=deferred(), requests=[], connections=0, completed=0, trackStopped=0, watchCalls=0;
 function el(id){if(!nodes.has(id)){const events={};nodes.set(id,{checked:false,disabled:false,events,addEventListener(n,f){(events[n]??=[]).push(f)},pause(){},fire(n){return Promise.all((events[n]??[]).map(f=>f({target:this})))}})}return nodes.get(id)}
 globalThis.document={querySelector:el,createElement(){return {getContext(){return {fillRect(){}}}}}};
 const track={stop(){trackStopped++}};
 const audio={getAudioTracks(){return [track]},getTracks(){return [track]}};
 Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{getUserMedia(){return mic.promise}}}});
 globalThis.AudioContext=class{constructor(){watchCalls++;throw Error('Unexpected microphone monitoring')}};
 globalThis.MediaStream=class{constructor(t){this.t=t}getTracks(){return this.t}addTrack(t){this.t.push(t)}};
 globalThis.fetch=(url)=>{requests.push(url);return url==='/session'?creds.promise:Promise.resolve({ok:true,json:async()=>({stop:null})})};
 globalThis.loadSDK=async()=>({GoogleGenAI:class{interactions={connect(){connections++;return conn.promise}}},InteractionWebRTCTransport:class{}});
 await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64')+'#'+stage);
 el('#cloud-consent').checked=true;
 const running=el('#start').fire('click');await tick();
 if(stage!=='microphone'){mic.resolve(audio);await tick();assert.ok(requests.includes('/session'))}
 if(stage==='connect'){creds.resolve({ok:true,json:async()=>({interactionId:'example',authToken:'synthetic',hostConnected:false})});await tick();assert.equal(connections,1)}
 el('#cloud-consent').checked=false;await el('#cloud-consent').fire('change');await tick();
 if(stage==='microphone'){mic.resolve(audio)}
 if(stage==='session'){creds.resolve({ok:true,json:async()=>({interactionId:'example',authToken:'synthetic',hostConnected:false})})}
 if(stage==='connect'){conn.resolve({async complete(){completed++}})}
 await running;await tick();
 assert.equal(trackStopped,1);
 assert.equal(watchCalls,0);
 assert.equal(connections,stage==='connect'?1:0);
 assert.equal(completed,stage==='connect'?1:0);
 assert.equal(requests.filter(x=>x==='/stop').length,stage==='microphone'?0:1);
 assert.equal(el('#start').disabled,false);
 console.log('PASS revoke during',stage);
}
