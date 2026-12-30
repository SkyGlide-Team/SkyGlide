"""Run D against C's pinned stateful fixture, without a real desktop or API.

From the D repository root, with pydantic 2 and jsonschema installed:
    python tests/track_d/check_c_handoff.py --c-root PATH_TO_C_CHECKOUT

The C checkout must contain intelligence/ and tests/track_c/. This script
imports C's actual WireSession, RuntimeDriver and independent A substitute.
It does not validate live speech, browser permissions or native execution.
"""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path


class RealClock:
    def __call__(self):
        return datetime.now(timezone.utc)

    def tick(self, seconds=1):
        # C's v0.3 reader orders multiple observations within one second.
        pass


def setup(c_root):
    from intelligence import RuntimeDriver
    from test_runtime_interruptions import LocalPort
    from test_wire_integration import Harness
    from track_d.live_bridge import LiveBridge, RuntimeDriverPort

    harness = Harness(start="dialog")
    clock = RealClock()
    harness.clock = harness.env.clock = clock
    harness.session._clock = clock
    port = LocalPort(harness)
    port.settle_ready = True
    driver = RuntimeDriver(harness.session, port)
    bridge = LiveBridge(RuntimeDriverPort(driver), session_id=harness.session.session_id,
                        task_id=harness.session.task_id)
    # C checks current request ownership through D. A's observation may still
    # mention an older value while C plans the correction, so its separate
    # evidence authority remains tied to observed fixture evidence.
    harness.session._slot_authority = bridge.slots.owns
    harness.session._session._slot_authority = bridge.slots.owns
    return harness, driver, bridge


def register_current_value(harness, bridge):
    refs = bridge.slots._refs
    harness.env.active = set(refs.values())
    for ref in refs.values():
        harness.env.slots[ref] = bridge.slots.resolve(ref)


def next_save(driver):
    for _ in range(10):
        tick = driver.tick()
        if tick.proposal and tick.proposal["op"] == "save":
            return tick.proposal
    raise AssertionError("C did not propose Save within ten ticks")


def correction_before_save(c_root):
    harness, driver, bridge = setup(c_root)
    try:
        epoch = bridge.input_started()
        first = bridge.submit_proposal(update_type="new",
            parameters={"folder_name": "دراستي_4250"}, epoch=epoch)
        assert first["status"] == "submitted"
        assert first["message"]["parameters"] == {"folder_name": "slot_001"}
        assert first["message"]["source"] == "voice"
        register_current_value(harness, bridge)

        old_save = next_save(driver)
        assert bridge.user_approval(old_save, approved=True) is True
        epoch = bridge.input_started()  # C freezes dispatch before resolution.
        changed = bridge.submit_proposal(update_type="modify",
            parameters={"folder_name": "مصادري_4250"}, epoch=epoch)
        assert changed["status"] == "submitted"
        assert changed["message"]["parameters"] == {"folder_name": "slot_002"}
        assert not bridge.slots.owns(bridge.slots.session_id, bridge.slots.task_id, "slot_001")
        assert harness.session.dispatch(old_save, authorize_and_start=harness.env.start) is False
        assert bridge.user_approval(old_save, approved=True) is False
        register_current_value(harness, bridge)

        new_save = next_save(driver)
        assert new_save["action_id"] != old_save["action_id"]
        assert bridge.user_approval(new_save, approved=True) is True
        assert driver.tick().status == "in_flight"
        assert driver.tick().status == "succeeded"
        assert harness.env.artifacts == [("مصادري_4250", None)]
        assert harness.env.history.count("save") == 1
        assert harness.session.state()["status"] == "completed"
        print("PASS D→C correction: old Save rejected; one final folder with exact name")
    finally:
        harness.close()


def local_stop(c_root):
    harness, driver, bridge = setup(c_root)
    try:
        epoch = bridge.input_started()
        result = bridge.submit_proposal(update_type="new",
            parameters={"folder_name": "تجربة_إيقاف"}, epoch=epoch)
        assert result["status"] == "submitted"
        register_current_value(harness, bridge)
        pending_save = next_save(driver)
        receipt = bridge.stop_button()  # Does not ask Gemini or wait for ASR.
        assert receipt.gate_closed and bridge.slots.closed
        assert harness.session.dispatch(pending_save, authorize_and_start=harness.env.start) is False
        assert harness.env.artifacts == []
        print("PASS D→C local Stop: pending Save cannot commit")
    finally:
        harness.close()


def text_contrasts(c_root):
    harness, driver, bridge = setup(c_root)
    try:
        epoch = bridge.input_started()
        first = bridge.final_user_transcript("سوي مجلد بالمفضلة اسمه اختبار", epoch=epoch)
        assert first["status"] == "submitted"
        epoch = bridge.input_started()
        assert bridge.final_user_transcript("لا توقف", epoch=epoch)["status"] == "clarify"
        assert not bridge.slots.closed
        epoch = bridge.input_started()
        named_stop = bridge.final_user_transcript("سمّه وقف", epoch=epoch)
        assert named_stop["status"] == "submitted"
        assert named_stop["message"]["update_type"] == "modify"
        assert bridge.slots.resolve("slot_002") == "وقف"
        print("PASS D text contrasts: negation is not cancel; literal وقف stays a name")
    finally:
        harness.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--c-root", required=True, type=Path)
    args = parser.parse_args()
    c_root = args.c_root.resolve()
    if not (c_root / "intelligence" / "runtime_driver.py").is_file() or not (
            c_root / "tests" / "track_c" / "test_wire_integration.py").is_file():
        parser.error("--c-root must contain C's intelligence/ and tests/track_c/")
    d_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(d_root))
    sys.path.insert(0, str(c_root))
    sys.path.insert(0, str(c_root / "tests" / "track_c"))
    correction_before_save(c_root)
    local_stop(c_root)
    text_contrasts(c_root)


if __name__ == "__main__":
    main()
