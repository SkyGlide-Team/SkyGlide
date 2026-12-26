"""Chrome 159 label variants, scoped to A's selected AX web document."""
from dataclasses import replace
from skyglide.macos import ScopedAxSource
from skyglide.desktop import open_bookmarks


class Chrome159(ScopedAxSource):
    def _element(self,node,element_id,box,area):
        e=super()._element(node,element_id,box,area)
        if e and e.document_id:
            key=(e.class_name,e.automation_id,e.role,e.raw_name)
            if key==("AXPopUpButton","menuButton","combobox","Organize"):
                return replace(e,role="button")
            if key==("AXRow","container","treeitem","Bookmarks Bar"):
                return replace(e,raw_name="Bookmarks bar")
        return e


def native(w):
    b=open_bookmarks(w.id)
    b._source.close()
    b._source=Chrome159(b._windows)
    return b


def run(window, report, mode):
    import json, os
    from pathlib import Path
    from time import monotonic,sleep
    from track_d.shared_voice import compose
    from track_d.local_control import APPROVAL_IDENTITY
    from mac_acceptance import check

    name="مجلد اختبار الماك"
    check(report["ax"],"Accessibility permission required")
    report.update(mode="AX + D transcript replay",cases={},synthetic_approval=True,
                  adapter="A open_bookmarks, Chrome159 exact AX aliases",gemini=False)
    scenarios=("deny","approve") if mode=="bookmarks" else ("cancel","stop-before","correction")
    for scenario in scenarios:
        allow=scenario in ("approve","correction")
        case=report["cases"][scenario]={}
        with window("bookmarks") as (w,profile,grant):
            backend=native(w)
            case["window_id"]=w.id
            path=profile/"Default"/"Bookmarks"
            def folders():
                return [x["name"] for x in json.loads(path.read_bytes())["roots"]["bookmark_bar"]["children"]
                        if x["type"]=="folder"]
            check(grant() and backend.read().bar_selected and folders()==[],"initial scope")
            v,starts,brain=compose(Path(os.environ["SKYGLIDE_A_ROOT"]),Path(__file__).resolve().parents[2],
                                   backend,profile.parent/"trial.db",grant)
            try:
                def submit(kind,value,text,previous=None):
                    epoch=v.arm()["epoch"]
                    if previous:
                        refused(previous)
                        case["rejected_at_onset"]=True
                    v.claim("offline")
                    v.stage("offline",epoch,dict(update_type=kind,skill_id="bookmarks.create_folder",
                            folder_name=value),text)
                    v.commit(v.status()["candidate"]["id"])

                def refused(old):
                    try:
                        v.approve(old,True)
                    except ValueError as exc:
                        check(str(exc)=="stale_approval","unexpected rejection")
                    else:
                        raise RuntimeError("old approval accepted")

                def approval(expected):
                    end=monotonic()+18
                    while monotonic()<end and not v.host.view().faulted:
                        current=v.status()["approval"]
                        if current and current["can_approve"] and current["folder_name"]==expected:
                            return {k:current[k] for k in APPROVAL_IDENTITY}
                        sleep(.06)
                    raise RuntimeError("no fresh Save")

                first="مسودة أولى" if scenario=="correction" else name
                submit("new",first,"سوي مجلد في المفضلة اسمه "+first)
                current=approval(first)
                if scenario=="cancel":
                    submit("cancel","","ألغ المهمة",current)
                    check(v.slots.closed,"unclosed cancellation")
                elif scenario=="stop-before":
                    case["stop"]=v.stop_from_control()
                else:
                    if scenario=="correction":
                        submit("modify",name,"لا، سمّه "+name,current)
                        fresh=approval(name)
                        refused(current)
                        check(fresh["intent_revision"]>current["intent_revision"],"revision did not advance")
                        case["rejected_after_update"]=True
                        current=fresh
                    check(v.approve(current,allow)["accepted"],"expired")
                deadline=monotonic()+16
                while monotonic()<deadline:
                    if v.host.view().status in {"succeeded","blocked","cancelled"} or v.host.view().faulted:
                        break
                    sleep(.06)
                case["status"]=v.host.view().status
                if "stop" not in case:
                    case["stop"]=v.stop_from_control()
                if allow:
                    end=monotonic()+12
                    while not folders() and monotonic()<end:
                        sleep(.25)
                sleep(1)
                case["disk_names"]=folders()
            finally:
                case["starts"]=starts
                case["closed"]=v.close()
                if hasattr(brain,"close"):
                    brain.close()
            case["save_starts"]=sum(op=="save" and ok for op,_,ok in starts)
            check(case["status"]==("succeeded" if allow else "cancelled")
                  and all(ok and rev==(2 if scenario=="correction" and i>=3 else 1)
                          for i,(_,rev,ok) in enumerate(starts))
                  and case["closed"] and case["stop"]["gate_closed"] and not case["stop"]["requires_reconciliation"]
                  and not case["stop"]["faulted"] and case["disk_names"]==([name] if allow else [])
                  and case["stop"]["verified_before_stop"] is allow
                  and [op for op,_,ok in starts if ok]==["open_organize","choose_add_folder","fill_name"]+
                    (["fill_name"] if scenario=="correction" else [])+(["save"] if allow else []),"unverified AX outcome")
