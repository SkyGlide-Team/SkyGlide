"""Exercise a fresh extracted MVP through visible controls. Only synthetic approvals."""
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from playwright.sync_api import sync_playwright, expect

URL = "http://127.0.0.1:8766/control"
root = Path(sys.argv[1]).resolve()
output = Path(sys.argv[2]).resolve()
assert not output.exists() and not (root/"test-user").exists()
tmp = root/"accept-tmp"
tmp.mkdir(mode=0o700)
env = dict(os.environ,TMPDIR=str(tmp))
for k in ("GEMINI_API_KEY","GOOGLE_API_KEY"):
    env.pop(k,None)
report = dict(synthetic_approvals=True, real_mac_ax=True, visible_console=True, audio=False, cases={})
alias = "تبديل اسم الدفتر"
initial, final = "مسودة أولى", "مصادر العرض ٢"
new_name = "ملفات مشروع الربيع ٧"


def expect_state(page, predicate, timeout=22):
    global last
    end = monotonic()+timeout
    while monotonic()<end:
        last = page.evaluate("""async () => (await fetch('/control/status',{method:'POST',
            headers:{'Content-Type':'application/json','X-Local-Control':document.querySelector('[name=local-control-token]').content},
            body:'{}'})).json()""")
        if last and predicate(last):
            return last
        page.wait_for_timeout(100)
    raise RuntimeError("state timeout")


def click(page, button, op=None, status=200):
    global last
    page.bring_to_front()
    with page.expect_response(lambda r:r.url==URL+"/"+(op or button),timeout=35000) as receipt:
        page.locator("#"+button).click(timeout=7000)
    r = receipt.value
    assert r.status==status, (button,r.status)
    last = None
    if button!="exit":
        expect_state(page,lambda v:True)
        page.wait_for_timeout(120)
    print(button,r.status,flush=True)
    return last["task"]["stop"] if button=="stop" else None


def stage(page,text):
    page.fill("#text",text)
    click(page,"send","text")
    expect(page.locator("#candidate")).to_have_text(text)
    click(page,"commit")
    expect(page.locator("#approve")).to_be_visible(timeout=18000)
    return expect_state(page,lambda v: v["task"]["approval"])["task"]["approval"]


def disk(path):
    return json.loads(path.read_bytes())["roots"]["bookmark_bar"]


def rejected(page, old):
    body = dict(id=last["id"],approved=True,identity={k:old[k] for k in
        ("session_id","task_id","intent_revision","plan_revision","action_id","observation_id","approval_id")})
    status = page.evaluate("""async body=>(await fetch('/control/approval',{method:'POST',
        headers:{'Content-Type':'application/json','X-Local-Control':document.querySelector('[name=local-control-token]').content},body:JSON.stringify(body)})).status""",body)
    assert status==409


def native(page, scenario):
    click(page,"select")
    expect_state(page,lambda v:v["kind"]=="folder")
    path, = tmp.glob("*/test/Default/Bookmarks")
    before = disk(path)
    assert not before["children"]
    prev = stage(page,"سوي مجلد في المفضلة اسمه "+initial)
    assert prev["folder_name"] == initial and prev["intent_revision"]==1
    if scenario=="correction":
        updated = stage(page,"لا، سمّه "+final)
        assert updated["intent_revision"]==2 and updated["folder_name"]==final
        assert updated["task_id"]==prev["task_id"]
        rejected(page,prev)
    if scenario in ("correction","stop-after"):
        click(page,"approve","approval")
        expect_state(page,lambda v:v["task"]["status"]=="succeeded" and v["task"]["verified"])
    if scenario=="cancel":
        click(page,"cancel")
        expect_state(page,lambda v:v["task"]["status"]=="cancelled")
    elif scenario.startswith("stop"):
        result = click(page,"stop")
        assert result["gate_closed"] and result["verified_before_stop"]==(scenario=="stop-after")
    page.wait_for_timeout(1200)
    state = expect_state(page,lambda v:True)["task"]
    after = disk(path)
    names = [c["name"] for c in after["children"]]
    expected = {"correction":[final],"stop-after":[initial]}.get(scenario,[])
    assert after["guid"]==before["guid"] and names==expected and state["saves"]==len(expected)
    assert state["verified"] and all(ok for _,_,ok in state["actions"])
    report["cases"][scenario] = dict(actions=state["actions"],disk_names=names,
        same_parent=True,stale_rejected=scenario=="correction",status=state["status"],
        stop_verified_before=(state["stop"] or {}).get("verified_before_stop"))
    click(page,"reset")


def run(page, first):
    global last
    last = None
    proc = subprocess.Popen([sys.executable,"-I","-B","start.py","--control-only"],
                            cwd=root,env=env,stdout=subprocess.PIPE,text=True)
    try:
        assert proc.stdout.readline().strip()=="SkyGlide "+URL
        page.goto(URL)
        expect_state(page,lambda v: True)
        if first:
            for case in ("correction","stop-before","stop-after","cancel"):
                native(page,case)
            click(page,"import")
            assert last["skills"]["status"]=="candidate"
            page.fill("#alias",alias)
            click(page,"review")
            assert last["skills"]["status"]=="reviewed"
        else:
            assert last["skills"]["alias"]==alias
            page.fill("#alias","غير معروفة")
            click(page,"learned",status=409)
            assert not last["task"]
            page.fill("#alias",alias)
            click(page,"learned")
            path, = (root/"test-user/labs").glob("*/Default/Bookmarks")
            before = disk(path)
            page.fill("#name",new_name)
            click(page,"rename")
            expect(page.locator("#approve")).to_be_visible(timeout=12000)
            assert last["task"]["approval"]["new_folder_name"]==new_name
            click(page,"approve","approval")
            expect_state(page,lambda v:v["task"]["verified"])
            state=last["task"]
            assert state["saves"]==1
            click(page,"reset")
            click(page,"revoke")
            assert last["skills"]["status"]=="retired"
        click(page,"exit","shutdown")
        assert proc.wait(timeout=16)==0
        if not first:
            after = disk(path)
            original = next(c for c in before["children"] if c["name"]=="دفاتر ٢٠٢٦")
            changed, = [c for c in after["children"] if c["name"]==new_name]
            assert before["guid"]==after["guid"] and [x["guid"] for x in before["children"]]==[x["guid"] for x in after["children"]]
            assert len(changed["children"])==2 and all(original[k]==changed[k] for k in ("id","guid","children"))
            assert not any(c["name"]=="دفاتر ٢٠٢٦" for c in after["children"])
            report["nb20"] = dict(post_exit_disk=True,alias_after_restart=True,unknown_refused=True,
                same_identity=True,ordered_children=2,new_name=new_name,retired=True,actions=state["actions"])
    except BaseException:
        print("Last UI state",last and last.get("task"),flush=True)
        if proc.poll() is None:
            try:
                page.locator("#exit").click(timeout=1200)
                proc.wait(timeout=12)
            except Exception:
                proc.terminate()
        raise


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=False,args=["--disable-background-networking"])
    for first in (True,False):
        page=browser.new_page(viewport={"width":1080,"height":780})
        page.set_default_timeout(8000)
        page.on("pageerror",lambda e: print("UI error",e))
        run(page,first)
        page.close()
    browser.close()
output.write_text(json.dumps(report,ensure_ascii=False,indent=2))
print("Verified",list(report["cases"]),report["nb20"],flush=True)
