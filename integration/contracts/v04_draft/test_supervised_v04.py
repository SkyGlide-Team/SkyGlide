"""Tests with A's pinned RuntimePort and A's existing simulated desktop backend.
No native Windows or production acceptance claims. Actual temp disk artifacts.
"""
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import pytest
from supervised_v04 import SupervisedContract, CREATE, FIND, PARTIAL

A=Path(os.environ["SKYGLIDE_A_ROOT"]).resolve()
BASE=Path(os.environ["SKYGLIDE_C_ROOT"]).resolve()/"integration/bc_handoff/SkyGlide_Contracts_v0.3.json"
sys.path[:0]=[str(A),str(A/"tests")]
import test_explorer_runtime_port as actual_a
from skyglide.explorer import ExplorerAdapter
from skyglide.explorer_runtime_port import ExplorerRuntimePort

def contract(skill=CREATE, **overrides):
    kwargs=dict(session_id="session_001",task_id="task_001",window_id="win_001",
                scope_ref="scope_001",skill_id=skill,supervised_test=True)
    return SupervisedContract(BASE,A,**dict(kwargs,**overrides))

class Lab(actual_a.Sandbox):
    """Use A's harness methods and A's backend, but pass real D validator to A's port."""
    def __init__(self,root,draft=None,skill=CREATE,value="Test folder",*,check=None):
        self.backend=actual_a.ExplorerBackend(root)
        adapter=ExplorerAdapter(self.backend,root,"lab",skill,session_id="session_001",settle_timeout=0.15)
        self.now=datetime.now(timezone.utc).replace(microsecond=0)
        self.contract=contract(skill)
        self.port=ExplorerRuntimePort(adapter,"task_001","win_001","scope_001",
            contract=self.contract,clock=lambda:self.now,check_approval=check or (lambda action,approval: True))
        self.port.set_intent(1,1,"slot_001",value)
        self.skill=skill

# Run existing A acceptance scenarios with the real opt-in validator in place.
@pytest.mark.parametrize("scenario",[
    "test_native_mutations_require_bound_approval_and_preserve_identity_through_rename",
    "test_stop_reports_partial_creation_for_exact_inflight_action",
    "test_type_filename_completes_search_without_enter",
    "test_execution_refuses_expired_replayed_or_untrusted_actions",
    "test_expiry_rechecked_at_native_dispatch",
    "test_stop_can_interrupt_the_port_before_native_commit",
    "test_rechecks_target_against_observation",
])
def test_actual_A_scenarios(tmp_path,monkeypatch,scenario):
    monkeypatch.setattr(actual_a,"Sandbox",Lab)
    getattr(actual_a,scenario)(tmp_path,None)

def test_explicit_opt_in_and_pins():
    with pytest.raises(ValueError,match="opt_in"):contract(supervised_test=False)
    with pytest.raises(ValueError,match="unsupported_skill"):contract("bookmarks.create_folder")
    with pytest.raises(ValueError,match="invalid_scope_identity"):contract(scope_ref="folder_lab")

def test_observation_and_actions_fail_closed(tmp_path):
    lab=Lab(tmp_path)
    with closing(lab.port) as port:
        obs=port.capture()
        a=lab.proposal(obs,0)
        for changes in (dict(session_id="session_002"),dict(task_id="task_002"),
                        dict(window_id="win_002"),dict(op="save"),dict(expires_at=a["timestamp"]),
                        dict(schema_version="0.3")):
            bad=dict(a,**changes)
            with pytest.raises(ValueError): lab.contract.validate(bad)
            assert not port.authorize_and_start(bad,None)
        for change in (dict(active_app="browser"),dict(screenshot_ref="shot_001"),
                       dict(elements=[obs["elements"][0],obs["elements"][0]])):
            with pytest.raises(ValueError):lab.contract.validate(dict(obs,**change))
        assert lab.backend.native_calls==[]

def test_partial_evidence_and_terminal_pair(tmp_path):
    lab=Lab(tmp_path)
    with closing(lab.port) as port:
        obs=lab.execute(port.capture(),0)
        partial=lab.execute(obs,1)
        assert partial["explorer_evidence"]["stage"]=="created_pending_name"
        state=dict(schema_version="0.4",message_type="TaskState",session_id="session_001",
            task_id="task_001",timestamp=partial["timestamp"],intent_revision=1,plan_revision=1,
            status=PARTIAL,skill_id=CREATE,skill_version=1,parameters={"folder_name":"slot_001"},
            active_app="files",completed_steps=2,total_steps=4,success_conditions=["folder_exact_name"],
            pending_approval=None,last_observation_id=partial["observation_id"],
            explorer_evidence=deepcopy(partial["explorer_evidence"]))
        assert lab.contract.verify_state(state,partial)
        for changes in (dict(status="cancelled"),dict(last_observation_id="obs_fff")):
            with pytest.raises(ValueError):lab.contract.verify_state(dict(state,**changes),partial)
        forged=deepcopy(partial); forged["explorer_evidence"]["scope_ref"]="scope_002"
        with pytest.raises(ValueError):lab.contract.validate(forged)
        forged=deepcopy(partial); forged["facts"]=[]
        with pytest.raises(ValueError):lab.contract.validate(forged)
        forged=deepcopy(partial); forged["explorer_evidence"]["independent_match_count"]=2
        with pytest.raises(ValueError):lab.contract.validate(forged)
        assert len(list(tmp_path.iterdir()))==1

def test_search_settlement_and_completed_state(tmp_path):
    lab=Lab(tmp_path,skill=FIND,value="notes.txt")
    (tmp_path/"notes.txt").touch()
    with closing(lab.port) as port:
        obs=lab.execute(port.capture(),0)
        lab.backend.after_commit=lambda:setattr(lab.backend,"results",(tmp_path/"notes.txt",))
        action=lab.proposal(obs,1)
        assert port.authorize_and_start(action,None)
        result,after=actual_a.settle(port)
        assert lab.contract.verify_settlement(action,result,after,current_slot_ref="slot_001")
        state=dict(schema_version="0.4",message_type="TaskState",session_id="session_001",
            task_id="task_001",timestamp=after["timestamp"],intent_revision=1,plan_revision=1,
            status="completed",skill_id=FIND,skill_version=1,parameters={"filename":"slot_001"},
            active_app="files",completed_steps=2,total_steps=2,success_conditions=["document_found"],
            pending_approval=None,last_observation_id=after["observation_id"],explorer_evidence=deepcopy(after["explorer_evidence"]))
        assert lab.contract.verify_state(state,after)
        for changes in (dict(action_id="act_fff"),dict(observation_after="obs_fff")):
            with pytest.raises(ValueError):lab.contract.verify_settlement(action,dict(result,**changes),after,current_slot_ref="slot_001")
        with pytest.raises(ValueError):lab.contract.verify_state(dict(state,parameters={"filename":"slot_002"}),after)
        wrong=deepcopy(after); wrong["explorer_evidence"]["observed_name_ref"]="slot_002"
        with pytest.raises(ValueError):lab.contract.validate(wrong)
        assert lab.backend.native_calls==["focus_search","type_filename"]

def test_normal_draft_still_blocks_explorer(tmp_path):
    lab=Lab(tmp_path)
    with closing(lab.port) as port:
        obs=port.capture()
        with pytest.raises(ValueError):lab.contract.draft.validate(obs)
        with pytest.raises(ValueError):lab.contract.draft.validate(lab.proposal(obs,0))

def test_partial_inflight_settlement_binds_result_to_real_artifact(tmp_path):
    from threading import Event
    from skyglide.runtime import ACTION_IDENTITY
    lab=Lab(tmp_path)
    release=Event()
    with closing(lab.port) as port:
        obs=lab.execute(port.capture(),0)
        action=lab.proposal(obs,1)
        lab.backend.after_commit=lambda:release.wait(2)
        try:
            assert port.authorize_and_start(action,lab.approval(action))
            assert port.request_cancel({key:action[key] for key in ACTION_IDENTITY})
        finally:
            release.set()
        result,after=actual_a.settle(port)
        assert result["status"]==PARTIAL
        assert lab.contract.verify_settlement(action,result,after,current_slot_ref="slot_001")
        forged=deepcopy(result); forged["explorer_evidence"]["artifact_ref"]="artifact_fff"
        with pytest.raises(ValueError):lab.contract.verify_settlement(action,forged,after,current_slot_ref="slot_001")
        assert (tmp_path/"New folder").is_dir()
