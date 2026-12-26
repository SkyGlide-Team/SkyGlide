// Demo-only window gate. The raw window track never enters Gemini's MediaStream.

export class PrivacyGate {
  constructor({rawPreview, safeCanvas, safePreview, consent, status}) {
    Object.assign(this, {rawPreview, safeCanvas, safePreview, consent, status});
    this.raw = null;
    this.filtered = null;
    this.ready = false;
    this.timer = null;
    consent.addEventListener("change", () => {
      if (!consent.checked) this.revoke();
    });
  }

  async chooseWindow() {
    this.stop();
    const stream = await navigator.mediaDevices.getDisplayMedia({
      video: {displaySurface: "window", frameRate: {ideal: 1, max: 1}},
      monitorTypeSurfaces: "exclude", selfBrowserSurface: "exclude", audio: false
    });
    const track = stream.getVideoTracks()[0];
    if (track?.getSettings().displaySurface !== "window") {
      stream.getTracks().forEach(item => item.stop());
      throw new Error("اختاري نافذة واحدة من قائمة المشاركة، وليس الشاشة كاملة");
    }
    this.raw = stream;
    try {
      track.addEventListener("ended", () => this.revoke());
      this.rawPreview.srcObject = stream;
      await new Promise(resolve => {
        if (this.rawPreview.readyState >= HTMLMediaElement.HAVE_METADATA) resolve();
        else this.rawPreview.addEventListener("loadedmetadata", resolve, {once: true});
      });
      await this.rawPreview.play();
      if (!this.rawPreview.videoWidth || !this.rawPreview.videoHeight) throw new Error("لا توجد إطارات من النافذة");
      this.safeCanvas.width = 640;
      this.safeCanvas.height = Math.max(1, Math.round(640 * this.rawPreview.videoHeight / this.rawPreview.videoWidth));
      this.draw();
      this.filtered = this.safeCanvas.captureStream(1);
      this.safePreview.srcObject = this.filtered;
      this.timer = setInterval(() => this.draw(), 1000);
      this.status.textContent = "المعاينة محلية. راجعي أن النافذة تحتوي بيانات تجريبية فقط، ثم وافقي واعتمديها.";
    } catch (error) {
      this.stop();
      throw error;
    }
  }

  confirm() {
    if (!this.raw || !this.consent.checked) {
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
    if (!this.ready || !this.consent.checked || !this.filtered) throw new Error("اعتمدي النافذة أولًا");
    return this.filtered.getVideoTracks()[0];
  }

    revoke() {
    this.ready = false;
    this.consent.checked = false;

    if (this.timer) clearInterval(this.timer);
    this.timer = null;

    if (this.raw)
      this.raw.getTracks().forEach(track => track.stop());

    if (this.filtered)
      this.filtered.getTracks().forEach(track => track.stop());

    this.raw = null;
    this.filtered = null;

    this.rawPreview.srcObject = null;
    this.safePreview.srcObject = null;

    this.draw();

    this.status.textContent =
      "توقفت مشاركة النافذة محليًا.";
  }

  stop() {
    this.revoke();
  }
}
