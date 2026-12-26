// Demo-only window gate. The raw window track never enters Gemini's MediaStream.
// This is consent gating, not automatic redaction of the selected window.

export class PrivacyGate {
  constructor({rawPreview, safeCanvas, safePreview, consent, status, onCaptureEnded}) {
    Object.assign(this, {rawPreview, safeCanvas, safePreview, consent, status, onCaptureEnded});
    this.raw = null;
    this.filtered = null;
    this.ready = false;
    this.timer = null;
    this.selection = null;
    consent.addEventListener("change", () => {
      if (!consent.checked) this.revoke();
    });
  }

  async chooseWindow() {
    this.stop();
    const selection = new AbortController();
    this.selection = selection;
    const current = () => this.selection === selection && !selection.signal.aborted;
    let stream;
    try {
      stream = await navigator.mediaDevices.getDisplayMedia({
        video: {displaySurface: "window", frameRate: {ideal: 1, max: 1}},
        monitorTypeSurfaces: "exclude", selfBrowserSurface: "exclude", audio: false
      });
      if (!current()) {
        stream.getTracks().forEach(track => track.stop());
        return false;
      }
      const track = stream.getVideoTracks()[0];
      if (track?.getSettings().displaySurface !== "window" || track.readyState !== "live") {
        stream.getTracks().forEach(item => item.stop());
        throw new Error("اختاري نافذة واحدة من قائمة المشاركة، وليس الشاشة كاملة");
      }
      this.raw = stream;
      track.addEventListener("ended", () => {
        if (!current()) return;
        this.revoke();
        this.onCaptureEnded?.();
      }, {once: true});
      this.rawPreview.srcObject = stream;
      if (this.rawPreview.readyState < HTMLMediaElement.HAVE_METADATA) {
        await new Promise(resolve => {
          const done = () => {
            this.rawPreview.removeEventListener("loadedmetadata", done);
            selection.signal.removeEventListener("abort", done);
            resolve();
          };
          this.rawPreview.addEventListener("loadedmetadata", done, {once: true});
          selection.signal.addEventListener("abort", done, {once: true});
        });
      }
      if (!current()) return false;
      await this.rawPreview.play();
      if (!current()) return false;
      if (track.readyState !== "live" || !this.rawPreview.videoWidth || !this.rawPreview.videoHeight) {
        throw new Error("لا توجد إطارات من النافذة");
      }
      this.safeCanvas.width = 640;
      this.safeCanvas.height = Math.max(1, Math.round(640 * this.rawPreview.videoHeight / this.rawPreview.videoWidth));
      this.draw();
      this.filtered = this.safeCanvas.captureStream(1);
      this.safePreview.srcObject = this.filtered;
      this.timer = setInterval(() => this.draw(), 1000);
      this.status.textContent = "المعاينة محلية. راجعي أن النافذة تحتوي بيانات تجريبية فقط، ثم وافقي واعتمديها.";
      return true;
    } catch (error) {
      // An abandoned picker/play request must not reset a newer selection.
      if (!current()) return false;
      this.stop();
      throw error;
    }
  }

  confirm() {
    if (!this.raw || !this.consent.checked ||
        this.raw.getVideoTracks()[0]?.readyState !== "live" ||
        this.filtered?.getVideoTracks()[0]?.readyState !== "live") {
      throw new Error("اختاري نافذة تجريبية ثم وافقي على إرسالها");
    }
    this.ready = true;
    this.draw();
    this.status.textContent = "جاهزة: ستُرسل النافذة المختارة فقط. أوقفي المشاركة إذا ظهر فيها محتوى خاص.";
  }

  draw() {
    const canvas = this.safeCanvas, context = canvas.getContext("2d");
    context.fillStyle = "black";
    context.fillRect(0, 0, canvas.width, canvas.height);
    if (!this.ready || !this.consent.checked || this.raw?.getVideoTracks()[0]?.readyState !== "live" ||
        this.rawPreview.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
    context.drawImage(this.rawPreview, 0, 0, this.rawPreview.videoWidth, this.rawPreview.videoHeight,
                      0, 0, canvas.width, canvas.height);
  }

  filteredTrack() {
    const track = this.filtered?.getVideoTracks()[0];
    if (!this.ready || !this.consent.checked ||
        this.raw?.getVideoTracks()[0]?.readyState !== "live" || track?.readyState !== "live") {
      throw new Error("اعتمدي النافذة أولًا");
    }
    return track;
  }

  revoke() {
    const selection = this.selection;
    this.selection = null;
    selection?.abort();
    this.ready = false;
    this.consent.checked = false;
    if (this.timer !== null) clearInterval(this.timer);
    this.timer = null;
    const raw = this.raw, filtered = this.filtered;
    this.raw = null;
    this.filtered = null;
    // Release tracks even if drawing or the preview element fails.
    try {
      this.draw();
    } finally {
      raw?.getTracks().forEach(track => track.stop());
      filtered?.getTracks().forEach(track => track.stop());
      this.rawPreview.srcObject = null;
      this.safePreview.srcObject = null;
      this.status.textContent = "توقفت مشاركة النافذة محليًا.";
    }
  }

  stop() {
    this.revoke();
  }
}
