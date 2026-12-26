"""Capture a selected macOS window as a video stream, using ScreenCaptureKit."""

from contextlib import contextmanager
from io import BytesIO
from threading import Event, Lock
from time import monotonic_ns

from .recording import _record


def _await_callback(start, *, error_code):
    finished = Event()
    results = []

    def complete(*result):
        results.extend(result)
        finished.set()

    start(complete)
    if not finished.wait(5) or not results or results[-1] is not None:
        raise RuntimeError(error_code)
    return results[0] if len(results) > 1 else None


def record_mac_window(window_id, output_root, *, consent, stop, fps, max_seconds, session_id=None):
    with mac_frame_source(window_id, consent=consent, stop=stop, fps=fps) as latest_frame:
        return _record(lambda: latest_frame()[0], output_root, consent=consent, stop=stop,
                       fps=fps, max_seconds=max_seconds, session_id=session_id)


@contextmanager
def mac_frame_source(window_id, *, consent, stop, fps):
    import AppKit
    import CoreMedia
    import Quartz
    import ScreenCaptureKit as sc
    import objc
    from PIL import Image
    from localdive.perception.macos import MacWindows

    if not Quartz.CGPreflightScreenCaptureAccess():
        raise PermissionError("screen_recording_permission_required")
    windows = MacWindows()

    def approved_window():
        window = next((entry for entry in windows.windows() if entry.id == window_id), None)
        if window is None or not window.pid or not window.focused:
            raise PermissionError("approved_window_unavailable")
        return window

    selected = approved_window()
    list_content = (
        sc.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_
    )
    content = _await_callback(
        lambda callback: list_content(True, True, callback),
        error_code="shareable_windows_unavailable",
    )
    if content is None:
        raise RuntimeError("shareable_windows_unavailable")
    target = next((window for window in content.windows()
                   if int(window.windowID()) == window_id
                   and int(window.owningApplication().processID()) == selected.pid), None)
    if target is None or approved_window().pid != selected.pid or not consent() or stop.is_set():
        raise PermissionError("approved_window_changed")

    content_filter = sc.SCContentFilter.alloc().initWithDesktopIndependentWindow_(target)
    config = sc.SCStreamConfiguration.alloc().init()
    _, _, width, height = selected.box
    config.setWidth_(width)
    config.setHeight_(height)
    config.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, fps))
    config.setQueueDepth_(3)
    config.setShowsCursor_(True)
    if hasattr(config, "setCapturesAudio_"):
        config.setCapturesAudio_(False)
    if hasattr(config, "setIncludeChildWindows_"):
        config.setIncludeChildWindows_(False)

    mailbox = {}
    lock, ready = Lock(), Event()
    context = Quartz.CIContext.contextWithOptions_(None)

    # Keep the protocol implementation reusable when several sessions are recorded.
    output_class = _stream_output_type(AppKit, objc)
    sink = output_class.alloc().init()

    def fail_stream():
        with lock:
            mailbox["error"] = True
        ready.set()

    def receive(sample):
        captured_at_ns = monotonic_ns()
        try:
            if stop.is_set() or not consent():
                return
            with objc.autorelease_pool():
                pixel_buffer = CoreMedia.CMSampleBufferGetImageBuffer(sample)
                if pixel_buffer is None:
                    return
                image = Quartz.CIImage.imageWithCVPixelBuffer_(pixel_buffer)
                cg_image = context.createCGImage_fromRect_(image, image.extent())
                if cg_image is None:
                    return
                bitmap = AppKit.NSBitmapImageRep.alloc().initWithCGImage_(cg_image)
                encoded = bitmap.representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {})
                with Image.open(BytesIO(bytes(encoded))) as png:
                    frame = png.convert("RGB")
        except Exception:
            fail_stream()
            return
        with lock:
            mailbox["frame"] = (frame, captured_at_ns)
        ready.set()

    sink.receive_frame = receive
    sink.fail_stream = fail_stream
    stream = sc.SCStream.alloc().initWithFilter_configuration_delegate_(content_filter, config, sink)
    ok, _ = stream.addStreamOutput_type_sampleHandlerQueue_error_(
        sink, sc.SCStreamOutputTypeScreen, None, None,
    )
    if not ok:
        raise RuntimeError("screen_stream_output_failed")

    def capture():
        if approved_window().pid != selected.pid:
            raise PermissionError("approved_window_changed")
        with lock:
            if "error" in mailbox or "frame" not in mailbox:
                raise RuntimeError("window_frame_unavailable")
            return mailbox["frame"]

    _await_callback(stream.startCaptureWithCompletionHandler_, error_code="screen_stream_start_failed")
    try:
        if not ready.wait(3):
            raise RuntimeError("window_frame_timeout")
        yield capture
    finally:
        _await_callback(stream.stopCaptureWithCompletionHandler_, error_code="screen_stream_stop_failed")


_output_class = None
_output_lock = Lock()


def _stream_output_type(appkit, objc):
    global _output_class
    with _output_lock:
        if _output_class is None:
            class SkyGlideScreenStreamOutput(appkit.NSObject, protocols=[
                objc.protocolNamed("SCStreamOutput"), objc.protocolNamed("SCStreamDelegate"),
            ]):
                def stream_didOutputSampleBuffer_ofType_(self, stream, sample, output_type):
                    self.receive_frame(sample)

                def stream_didStopWithError_(self, stream, error):
                    self.fail_stream()

            _output_class = SkyGlideScreenStreamOutput
        return _output_class
