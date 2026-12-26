import assert from "node:assert/strict";
import { PrivacyGate } from "../../track_d/live_ui/privacy_gate.js";

globalThis.HTMLMediaElement = {HAVE_CURRENT_DATA: 2};
const painted = [];
const context = {
  fillRect(...args) { painted.push(["black", ...args]); },
  drawImage(...args) { painted.push(["window", ...args.slice(1)]); },
  set fillStyle(value) { assert.equal(value, "black"); }
};
const consent = {checked: true, addEventListener() {}};
const preview = {readyState: 2, videoWidth: 100, videoHeight: 100, srcObject: null};
const gate = new PrivacyGate({rawPreview: preview,
  safeCanvas: {width: 100, height: 100, getContext() { return context; }},
  safePreview: {}, consent, status: {textContent: ""}});
let stopped = false;
gate.raw = {getVideoTracks() { return [{readyState: "live"}]; },
            getTracks() { return [{stop() { stopped = true; }}]; }};
gate.draw();
assert.deepEqual(painted, [["black", 0, 0, 100, 100]]);
gate.confirm();
assert.deepEqual(painted.at(-1), ["window", 0, 0, 100, 100, 0, 0, 100, 100]);
painted.length = 0;

let filteredStopped = false;

gate.filtered = {
  getTracks() {
    return [{
      stop() { filteredStopped = true; }
    }];
  }
};

gate.safePreview.srcObject = gate.filtered;
gate.timer = setInterval(() => {}, 1000);
gate.timer.unref();

gate.revoke();

assert.equal(filteredStopped, true);
assert.equal(gate.timer, null);
assert.equal(gate.filtered, null);
assert.equal(gate.safePreview.srcObject, null);
assert.equal(stopped, true);
assert.equal(consent.checked, false);
assert.deepEqual(painted, [["black", 0, 0, 100, 100]]);
console.log("Window capture requires consent and turns black on revoke.");
