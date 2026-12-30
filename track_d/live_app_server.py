"""Local-only session broker for the Track D Gemini Live client.

Run: GEMINI_API_KEY=... python -m track_d.live_app_server
The API key stays on this local server. No audio or screenshots pass through it.
"""
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from uuid import uuid4
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from track_d.intent_bridge import TaskSlots
from track_d.live_bridge import EventHostPort, LiveBridge
from track_d.local_control import LocalControl

HERE = Path(__file__).parent / "live_ui"
API = "https://generativelanguage.googleapis.com/v1beta/interactions"
TASKS = {}
DEMO_EPOCHS = {}
LOCAL_CONTROL = None
LOCAL_TOKEN = secrets.token_urlsafe(32)
TASKS_LOCK = Lock()
INTENT_TOOL = {"type": "function", "name": "propose_user_intent",
               "description": "Propose the user's current computer task only when the current utterance explicitly contains the requested folder name. Do not infer a name from the screen or prior turns. This never executes an action.",
               "parameters": {"type": "object", "properties": {
                   "update_type": {"type": "string", "enum": ["new", "modify", "cancel"]},
                   "skill_id": {"type": "string", "description": "Use bookmarks.create_folder for this first supported task."},
                   "folder_name": {"type": "string", "description": "Copy the requested folder name exactly; empty for cancel."}},
                   "required": ["update_type", "skill_id", "folder_name"]}}
LIVE_MODELS = {"gemini-live-1", "gemini-live-duplex-1"}


def bind_shared_host(factory):
    """Legacy preview wiring is no longer a trusted execution authority.

    Use bind_event_host(host, slots=...) before main() for the real local
    control origin. Kept explicit so old callers don't silently execute.
    """
    raise RuntimeError("use_bind_event_host_for_trusted_local_controls")


def bind_event_host(host, *, slots):
    """Called once by the trusted Shared Host in its own Python process.
    The caller provides its actual C EventHost and the same D slot store wired
    into C's authority and A's runtime. No new host/worker is constructed here.
    """
    from intelligence.event_host import EventHost
    if not isinstance(host, EventHost):
        raise TypeError("actual_event_host_required")
    global LOCAL_CONTROL
    if LOCAL_CONTROL is not None:
        raise RuntimeError("local_host_already_bound")
    bridge = LiveBridge(EventHostPort(host), session_id=slots.session_id,
                        task_id=slots.task_id, slots=slots)
    LOCAL_CONTROL = LocalControl(bridge)
    return LOCAL_CONTROL


def validate_spoken_request(proposal, user_text):
    """Fail closed when a proposed literal value was not spoken this turn."""
    if not isinstance(user_text, str) or not 0 < len(user_text.strip()) <= 1024:
        raise ValueError("missing_user_transcript")
    kind, name = proposal["update_type"], proposal["folder_name"]
    if kind == "cancel":
        if not re.fullmatch(r"(?:ألغ المهمة|الغ المهمة|إلغاء المهمة|كنسل المهمة|cancel(?: the task)?|غيرت رأيي)[،.! ]*", user_text.strip(), re.I):
            raise ValueError("cancel_not_spoken")
        return
    if name.strip() in {"اسمه", "اسمه؟", "اسم", "الاسم", "مجلد", "المجلد", "نفسه", "الأول", "السابق", "كذا"}:
        raise ValueError("name_not_spoken")
    cue = re.search(r"(?:\b(?:اسمه|اسمها|اسم|سمّ?يه|سمّ?ه|باسم|إلى|الى|to)\b)\s*[:،]?\s*[\"«']?(.+)$", user_text, re.I)
    if cue is None:
        raise ValueError("name_not_spoken")
    spoken_name = cue.group(1).strip()
    if spoken_name not in {name, name + '"', name + "»", name + "'"}:
        raise ValueError("name_not_spoken")
    if re.match(r"^\s*(?:لا\s+(?:تسو|تنشئ|تعدل|تغير|توقف)|do not|don.t|never)", user_text, re.I):
        raise ValueError("negated_request")
    if kind == "modify" and not re.search(r"(?:اسم|سم|عدل|عدّل|غير|غيّر|بدل|بدّل|rename)", user_text, re.I):
        raise ValueError("rename_not_spoken")


def reject_unsupported_proposal(proposal, user_text):
    if proposal["update_type"] != "cancel" and proposal["folder_name"].strip() in {
            "اسمه", "اسم", "الاسم", "المجلد", "نفسه", "الأول", "السابق", "كذا"}:
        raise ValueError("missing_new_name")
    if isinstance(user_text, str) and re.search(r"(?:داخل المجلد|في المجلد|داخل الملف|في الملف)", user_text):
        raise ValueError("unsupported_task")


def accept_proposal(interaction_id, proposal, *, user_text=None, input_epoch=None, require_transcript=False):
    if not isinstance(proposal, dict) or set(proposal) != {"update_type", "skill_id", "folder_name"}:
        raise ValueError("invalid_fields")
    if proposal["skill_id"] != "bookmarks.create_folder":
        raise ValueError("unsupported_skill")
    kind, name = proposal["update_type"], proposal["folder_name"]
    if kind not in ("new", "modify", "cancel") or not isinstance(name, str):
        raise ValueError("invalid_values")
    if kind == "cancel" and name:
        raise ValueError("cancel_must_have_no_values")
    if kind != "cancel" and not name.strip():
        raise ValueError("missing_name")
    reject_unsupported_proposal(proposal, user_text)
    if require_transcript:
        validate_spoken_request(proposal, user_text)
    with TASKS_LOCK:
        slots = TASKS.get(interaction_id)
        if slots is None:
            raise ValueError("unknown_session")
        if require_transcript and (type(input_epoch) is not int or input_epoch <= 0 or
                                   DEMO_EPOCHS.get(interaction_id) != input_epoch):
            raise ValueError("stale_user_input")
        if kind == "modify" and slots.current_value("folder_name") == name:
            try:
                validate_spoken_request(proposal, user_text)
            except ValueError as exc:
                raise ValueError("missing_new_name") from exc
        # Local interaction fixture only. The production bridge prepares and
        # commits after a real C receipt; this endpoint is not connected to C.
        message = slots.update(update_type=kind,
                               parameters={} if kind == "cancel" else {"folder_name": name},
                               source="voice")
    return message


def google_post(url, body, key):
    request = Request(url, json.dumps(body).encode("utf-8"),
                      {"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    with urlopen(request, timeout=30) as response:
        return json.load(response)


class Handler(BaseHTTPRequestHandler):
    def _local_origin(self):
        return "http://" + self.headers.get("Host", "")

    def _valid_host(self):
        port = self.server.server_address[1]
        return (self.client_address[0] == "127.0.0.1"
                and self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"})

    def do_GET(self):
        if not self._valid_host():
            self.send_error(403)
            return
        # A module from an external SDK runs with its embedding page's origin.
        # Never serve the cloud preview at the trusted host's origin.
        if LOCAL_CONTROL is not None and self.path not in {"/control", "/control.js"}:
            self.send_error(404)
            return
        files = {"/control": ("control.html", "text/html; charset=utf-8"),
                 "/control.js": ("control.js", "text/javascript; charset=utf-8"),"/": ("index.html", "text/html; charset=utf-8"),
                 "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                 "/privacy_gate.js": ("privacy_gate.js", "text/javascript; charset=utf-8")}
        if self.path not in files:
            self.send_error(404)
            return
        name, mime = files[self.path]
        data = (HERE / name).read_bytes()
        if name == "control.html":
            data = data.replace(b"%%LOCAL_TOKEN%%", LOCAL_TOKEN.encode("ascii"))
        self.send_response(200)
        if name in {"control.html", "control.js"}:
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if not self._valid_host() or self.headers.get("Origin") != self._local_origin():
            self.reply(403, {"error": "local_origin_required"})
            return
        if self.path.startswith("/control/"):
            if not secrets.compare_digest(self.headers.get("X-Local-Control", ""), LOCAL_TOKEN):
                self.reply(403, {"error": "local_control_required"})
                return
            if LOCAL_CONTROL is None:
                self.reply(503, {"error": "shared_event_host_not_bound"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("invalid_size")
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError("invalid_body")
                if self.path == "/control/status" and not body:
                    result = LOCAL_CONTROL.status()
                elif self.path == "/control/stop" and not body:
                    result = LOCAL_CONTROL.stop()
                elif self.path == "/control/approval" and set(body) == {"identity", "approved"}:
                    result = LOCAL_CONTROL.approve(body["identity"], approved=body["approved"])
                else:
                    raise ValueError("invalid_control")
                self.reply(200, result)
            except (ValueError, KeyError, TypeError) as exc:
                self.reply(409, {"error": str(exc)})
            except Exception:
                self.reply(503, {"error": "control_failed_check_actual_host"})
            return
        if LOCAL_CONTROL is not None:
            self.send_error(404)
            return
        if self.path == "/input_started":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError("invalid_size")
                interaction_id = json.loads(self.rfile.read(size))["interactionId"]
                with TASKS_LOCK:
                    if interaction_id not in TASKS:
                        raise ValueError("unknown_session")
                    DEMO_EPOCHS[interaction_id] += 1
                    epoch = DEMO_EPOCHS[interaction_id]
                self.reply(200, {"inputEpoch": epoch, "hostConnected": False})
            except (ValueError, KeyError, TypeError) as exc:
                self.reply(400, {"error": str(exc)})
            return
        if self.path == "/intent":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("invalid_size")
                body = json.loads(self.rfile.read(size))
                interaction_id, proposal = body["interactionId"], body["proposal"]
                user_text = body.get("userText")
                message = accept_proposal(interaction_id, proposal, user_text=user_text,
                                          input_epoch=body.get("inputEpoch"), require_transcript=True)
                self.reply(200, {"status": "prepared_not_sent_to_c", "intentUpdate": message})
            except (ValueError, KeyError, TypeError) as exc:
                self.reply(400, {"error": str(exc)})
            return
        if self.path == "/stop":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError("invalid_size")
                interaction_id = json.loads(self.rfile.read(size))["interactionId"]
                with TASKS_LOCK:
                    slots = TASKS.pop(interaction_id, None)
                    DEMO_EPOCHS.pop(interaction_id, None)
                    if slots:
                        slots.close()
                # The preview only closes its own state; never claims native STOP.
                self.reply(200, {"status": "local_session_closed", "c_connected": False, "stop": None})
            except (ValueError, KeyError, TypeError) as exc:
                self.reply(400, {"error": str(exc)})
            return
        if self.path != "/session":
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 512:
                raise ValueError("invalid_size")
            options = json.loads(self.rfile.read(size)) if size else {}
            if not isinstance(options, dict) or set(options) - {"model", "voiceConsent"}:
                raise ValueError("invalid_options")
            if options.get("voiceConsent") is not True:
                raise ValueError("voice_consent_required")
            model = options.get("model", "gemini-live-1")
            if model not in LIVE_MODELS:
                raise ValueError("unsupported_model")
        except (ValueError, TypeError) as exc:
            self.reply(400, {"error": str(exc)})
            return
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            self.reply(503, {"error": "Set GEMINI_API_KEY locally before starting."})
            return
        try:
            interaction = google_post(API, {
                "model": model, "store": False,
                "system_instruction": (
                    "You are SkyGlide's Arabic voice interface. Speak in Saudi Arabic, one short sentence. "
                    "You can PREPARE a request for a separate planner, but you cannot execute on this device. "
                    "When the user asks to create a bookmarks folder, corrects its name, or cancels "
                    "that active request, call propose_user_intent only if the current speech gives an explicit name "
                    "for new or modify. Otherwise ask for the missing name. Copy the requested name exactly. "
                    "Never infer a name or task status from the screen or an earlier turn. "
                    "For cancellation use update_type cancel and an empty folder_name. "
                    "The function only prepares a message; it never executes anything. "
                    "After a successful function result, briefly say the request was recorded for planning, "
                    "not completed. If the function result says missing_new_name, ask only for the new "
                    "folder name and keep the current task. For task_not_started, ask for a full new "
                    "folder request. For other rejections, say nothing was recorded. "
                    "Never claim success after a rejected result. "
                    "You have no file or action result. Never claim a file exists, was edited, or was saved. "
                    "Writing inside a folder is unsupported. After cancellation the old task is closed; "
                    "a vague request to return to an old "
                    "name requires clarification and must not be described as completed. "
                    "For other tasks, say they are not supported yet."
                ),
                "tools": [INTENT_TOOL],
                "generation_config": {"thinking_level": "low"},
            }, key)
            token = google_post(f"{API}/{interaction['id']}/auth_tokens", {}, key)
            # The external SDK never receives a real host or its control token.
            with TASKS_LOCK:
                TASKS[interaction["id"]] = TaskSlots("session_" + uuid4().hex,
                                                      "task_" + uuid4().hex,
                                                      "bookmarks.create_folder")
                DEMO_EPOCHS[interaction["id"]] = 0
            self.reply(200, {"interactionId": interaction["id"], "authToken": token["auth_token"],
                             "model": model, "hostConnected": False})
        except (HTTPError, URLError, KeyError, ValueError) as exc:
            self.reply(502, {"error": "Gemini session could not start", "kind": type(exc).__name__})

    def reply(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass  # No transcript or token logging.


def main():
    # Distinct origins: third-party preview JavaScript cannot access host control.
    address = ("127.0.0.1", 8766 if LOCAL_CONTROL is not None else 8765)
    print(f"SkyGlide D: http://{address[0]}:{address[1]}" + ("/control" if LOCAL_CONTROL is not None else ""))
    if LOCAL_CONTROL is None:
        print("Voice preview only; real controls require bind_event_host in the trusted host process.")
    else:
        print("Trusted local controls; no cloud SDK or Gemini session at this origin.")
    ThreadingHTTPServer(address, Handler).serve_forever()


if __name__ == "__main__":
    main()
