"""Small scoped transfer trial. Only a new Calculator PID, no user documents."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic,sleep

import AppKit
from Foundation import NSDate,NSRunLoop
import objc
from localdive.perception.macos import MacWindows
from intelligence import AdaptiveEngine, ActionTemplate, Condition, Effect, EvidenceFact, Transition, WorldState
from intelligence.decision_router import DecisionRouter
from intelligence.intent_adapter import GoalDelta,IntentEvent
from mac_controls import NamedButtons

LABELS={**{str(i):str(i) for i in range(10)},"+":"Add","*":"Multiply","-":"Subtract"}
ALLOWED=set(LABELS.values())|{"All Clear","Clear","Equals"}
SCOPE="new_calculator"


def check(ok,error):
    if not ok:
        raise RuntimeError(error)


def display(reader,window):
    reader.read(window)
    pending=[(reader._root(window),"")]
    fields={}
    for _ in range(240):
        if not pending:
            break
        node,scope=pending.pop()
        get=lambda key:reader._attribute(node,"AX"+key)
        if get("Role")=="AXScrollArea":
            scope=get("Description")
        if get("Role")=="AXStaticText" and scope in {"Edit field","Last Expression"}:
            check(scope not in fields,"ambiguous display")
            fields[scope]=str(get("Value")).translate(str.maketrans({"\u200e":"","×":"*","−":"-"," ":""}))
        pending.extend((child,scope) for child in get("Children") or [])
    check(not pending and "Edit field" in fields,"display unavailable")
    return fields["Edit field"],fields.get("Last Expression","")


def operations(text,goal,buttons):
    """Build append, operator replacement and evaluate operators from available affordances.
    Never derive a button from a number at a fixed location.
    """
    if not re.fullmatch(r"[1-9](?:[+*-][1-9]){1,2}",goal):
        return ()
    ops=[]
    def add(label,before,fact,value):
        if label in buttons and label in ALLOWED:
            ops.append(Transition(transition_id="op"+str(len(ops)),application="calculator",scope_id=SCOPE,
                action=ActionTemplate(type="click",target=label),preconditions=(Condition(fact="text",value=before),),
                expected_effects=(Effect(fact=fact,value=value),),status="approved",reviewed_by="lab",
                evidence_refs=("liveAX",),reviewed_evidence_refs=("numeric-buttons-only",)))
    for prefix in sorted({x[:i] for x in (goal,text) for i in range(1,len(x)+1)},reverse=True):
        if goal.startswith(prefix):
            add(LABELS[prefix[-1]],prefix[:-1] or "0","text",prefix)
        # A's policy requires approval for Delete, so it is never offered.
        if prefix[-1] in "+-*" and goal.startswith(prefix[:-1]) and len(goal)>=len(prefix):
            replacement=goal[:len(prefix)]
            if replacement!=prefix:
                add(LABELS[replacement[-1]],prefix,"text",replacement)
    add("Equals",goal,"evaluated",goal)
    return tuple(ops)


def task(reader,w,first,correction,oracle):
    actions=[]
    graph=[]
    serial=0
    routes=[]
    engine=AdaptiveEngine(task_id="calc",application="calculator",scope_id=SCOPE,window_id=str(w.id),
        operators=lambda:graph,planner=DecisionRouter(focus="search",trace=lambda t:routes.append(t.route)),
        max_actions=12)
    def observe():
        nonlocal serial
        serial+=1
        oid="obs"+str(serial)
        text,result=display(reader,w)
        buttons={e.name for e in reader.read(w) if e.enabled and e.role=="button"}
        graph[:]=operations(text,goal,buttons)
        facts={"text":text,"evaluated":result}
        return WorldState(application="calculator",scope_id=SCOPE,window_id=str(w.id),observation_id=oid,
            timestamp_ms=serial,facts={k:EvidenceFact(key=k,value=v,observation_id=oid) for k,v in facts.items()})
    def intent(rev):
        epoch=engine.begin_input()
        check(engine.apply_intent(IntentEvent(intent_id=str(rev),task_id="calc",update_type="modify" if rev else
            "new_task",base_intent_revision=rev),input_epoch=epoch,
            resolution=GoalDelta(upserts=(Condition(fact="evaluated",value=goal),))),"update")
        token=engine.observation_token()
        state=observe()
        engine.observe(state,capture_token=token)
        return state
    buttons={e.name for e in reader.read(w) if e.enabled and e.role=="button"}
    if "All Clear" not in buttons:
        check(re.fullmatch(r"[0-9+*-]{1,8}",display(reader,w)[0]),"unfamiliar initial state")
        reader.press(w,"Clear",ALLOWED)
        sleep(.2)
    if display(reader,w)[0]!="0":
        reader.press(w,"All Clear",ALLOWED)
    sleep(.2)
    goal=first
    state=intent(0)
    check(state.known_values()["text"]=="0","clear failed")
    stale=False
    for _ in range(14):
        lease=engine.next_action()
        if not lease:
            break
        if correction and not stale and len(actions)==2:
            goal=correction
            state=intent(1)
            stale=not engine.dispatch(lease,start_authorized=lambda _:True)
            check(stale,"stale dispatch")
            continue
        label=lease.transition.action.target
        before=state.known_values()["text"]
        def start(_):
            if display(reader,w)[0]!=before:
                return False
            reader.press(w,label,ALLOWED)
            return True
        check(engine.dispatch(lease,start_authorized=start),"start refused")
        actions.append(label)
        sleep(.18)
        state=observe()
        print("AX step completed",label,flush=True)
        engine.finish_action(action_id=lease.action_id,intent_revision=lease.intent_revision,
                             plan_revision=lease.plan_revision,status="completed",after=state)
    actual,expr=display(reader,w)
    status=engine.snapshot().status
    check(status=="succeeded" and expr==goal and actual==str(oracle) and bool(correction)==stale,"result mismatch")
    return dict(goal=goal,original=first,stale_rejected=stale,actions=actions,
                actual=actual,oracle=oracle,last_expression=expr,routes=routes,status=status)


def run():
    with objc.autorelease_pool():
        running=lambda:AppKit.NSRunningApplication.runningApplicationsWithBundleIdentifier_("com.apple.calculator")
        prior={a.processIdentifier() for a in running()}
        subprocess.run(["/usr/bin/open","-n","-a","Calculator"],check=True)
        end=monotonic()+8
        while monotonic()<end:
            new=[a for a in running() if a.processIdentifier() not in prior]
            if len(new)==1:
                break
            sleep(.15)
        else:
            raise RuntimeError("no new PID")
        app=new[0]
        source=MacWindows()
        reader=NamedButtons(source)
        try:
            app.activateWithOptions_(AppKit.NSApplicationActivateIgnoringOtherApps)
            sleep(1.4)
            w,=[v for v in source.windows() if v.pid==app.processIdentifier() and v.focused]
            choices={e.name for e in reader.read(w) if e.enabled and e.role=="button"}
            check(not operations("0","delete",choices),"unsupported request")
            return dict(application="macOS Calculator",source="A ScopedAxSource + C NamedButtons",
                buttons=len(choices),unsupported_refused=True,
                trials=[task(reader,w,"3+4*2",None,3+4*2),task(reader,w,"7+2","7*3",7*3)])
        finally:
            reader.close()
            app.terminate()


if __name__=="__main__":
    AppKit.NSApplication.sharedApplication()
    with Path(sys.argv[1]).open("x") as output, ThreadPoolExecutor(max_workers=1) as worker:
        job=worker.submit(run)
        while not job.done():
            NSRunLoop.mainRunLoop().runUntilDate_(NSDate.dateWithTimeIntervalSinceNow_(.025))
        json.dump(job.result(),output,indent=2)
