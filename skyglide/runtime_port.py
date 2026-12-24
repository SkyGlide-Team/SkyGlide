"""Track C RuntimePort backed by a single locally authorized Windows task."""

from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, Lock

from .runtime import FolderRuntime, Refused
from .skyglide_contracts import ContractError


class RuntimePort:
    def __init__(self, runtime: FolderRuntime):
        self.runtime = runtime
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="skyglide-action")
        self._lock = Lock()
        self._inflight: Future | None = None
        self._closed = False

    def capture(self) -> dict:
        return self.runtime.observe()

    def authorize_and_start(self, action: dict, approval: dict | None) -> bool:
        """Return true only once the single native dispatch reaches commit."""
        with self._lock:
            if self._closed or self._inflight is not None:
                return False
            try:
                # C can replan against the same captured observation. A accepts
                # newer plans only for the already bound local intent and view.
                self.runtime.release(action, approval, advance_plan=True)
            except (Refused, ContractError):
                return False

            decided = Event()
            committed = Event()

            def on_commit():
                committed.set()
                decided.set()

            def run():
                try:
                    return self.runtime.execute(action, on_commit=on_commit)
                finally:
                    decided.set()

            future = self._worker.submit(run)
            decided.wait()
            if not committed.is_set():
                future.result()
                return False
            self._inflight = future
            return True

    def poll_result(self) -> tuple[dict, dict] | None:
        """Retrieve one settlement in C's (result, after) order."""
        with self._lock:
            future = self._inflight
            if future is None or not future.done():
                return None
            after, result = future.result()
            if after is None:
                # Preserve the completed v0.3 result and obtain independent evidence.
                # If the approved view is unavailable, surface the error and keep
                # the operation in flight until reconciliation is possible.
                after = self.runtime.reconcile()
                result = {**result, "timestamp": max(result["timestamp"], after["timestamp"])}
            self._inflight = None
            return result, after

    def request_cancel(self, identity: dict) -> bool:
        return self.runtime.cancel_action(identity)

    def close(self):
        self.runtime.cancel()
        with self._lock:
            self._closed = True
        self._worker.shutdown(wait=True)
