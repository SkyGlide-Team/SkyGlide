"""Disposable, offline real Chrome store. No user profile or team candidate input."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from time import monotonic,sleep
from uuid import uuid4

from playwright.sync_api import sync_playwright
from skyglide.bookmarks_rename import RenameApprovalRequest, rename_source
from integration.nb20_rename.shared import supervised_rename
from integration.nb20_rename.windows_acceptance import approval, command, identity, wait_for, bar, require

OLD="دفاتر ٢٠٢٦"
CONFLICT="Archive"
FINAL="دفاتر Project ١٧"
DRAFT="مسودة March"
URL="chrome://bookmarks/"


class Browser:
    """Marshal every UI call onto Playwright's owner thread."""
    def __init__(self,root):
        self.root=root
        self.pool=ThreadPoolExecutor(max_workers=1)
        self._window_id=uuid4().int
        self.count=0
        self.path=root/"Default"/"Bookmarks"

    def invoke(self,fn,*args):
        return self.pool.submit(fn,*args).result(timeout=30)

    def start(self):
        self.pw=sync_playwright().start()
        self.context=self.pw.chromium.launch_persistent_context(str(self.root),channel="chrome",
            headless=True,locale="en-US",offline=True,viewport={"width":1080,"height":740},
            args=["--disable-sync","--disable-background-networking","--lang=en-US"])
        self.page=self.context.pages[0]
        self.page.set_default_timeout(2500)
        self.page.goto(URL)
        self.role("button","Organize").wait_for()
        self.add(OLD)
        self.add(CONFLICT)
        self.role("row",OLD).dblclick()
        self.add("Weekly")
        self.add("مرفقات")
        self.role("treeitem","Bookmarks Bar").click()
        self.page.set_viewport_size({"width":870,"height":630})
        deadline=monotonic()+10
        while monotonic()<deadline:
            if self.path.exists():
                data=bar(self.path)
                if len(data["children"])==2 and any(len(x["children"])==2 for x in data["children"]):
                    return
            sleep(.2)
        raise RuntimeError("setup did not persist")

    def role(self,role,name):
        return self.page.get_by_role(role,name=name,exact=True)

    def add(self,name):
        self.role("button","Organize").click()
        self.role("menuitem","Add new folder").click()
        self.page.get_by_role("textbox").fill(name)
        self.role("button","Save").click()
        self.role("row",name).wait_for()

    def check(self):
        if len(self.context.pages)!=1 or not self.page.url.startswith(URL):
            return False
        return self.role("treeitem","Bookmarks Bar").get_attribute("aria-selected")=="true"

    def read(self):
        return SimpleNamespace(bar_selected=self.invoke(self.check))

    def rename_folder(self,path,old,new,**kwargs):
        self.invoke(self.rename,path,old,new,kwargs)

    def rename(self,path,old,new,checks):
        require(path==self.path and self.check(),"scope changed")
        parent,src=rename_source(path,old,new)
        pair=parent["guid"],src["guid"]
        require(pair==checks["expected_scope"] and not checks["cancelled"](),"wrong scope")
        self.role("row",old).click(button="right")
        self.role("menuitem","Rename").click()
        field=self.page.get_by_role("textbox")
        require(field.input_value()==old,"wrong editor")
        field.fill(new)
        root,current=rename_source(path,old,new)
        require((root["guid"],current)==(pair[0],src) and field.input_value()==new,"stale")
        req=RenameApprovalRequest(uuid4().hex,self._window_id,*pair,old,new)
        require(checks["approve"](req) and not checks["cancelled"](),"approval expired")
        self.count+=1
        self.role("button","Save").click()
        end=monotonic()+10
        while monotonic()<end:
            data=bar(path)
            matches=[x for x in data["children"] if x["name"]==new]
            if len(matches)==1 and not any(x["name"]==old for x in data["children"]):
                require(data["guid"]==pair[0] and all(matches[0][k]==src[k] for k in ("guid","id","children")),"changed identity")
                return
            sleep(.15)
        raise RuntimeError("unverified")

    def close(self):
        if hasattr(self,"context"):
            self.context.close()
        if hasattr(self,"pw"):
            self.pw.stop()


def trial(browser):
    initial=bar(browser.path)
    report={}
    for stage in ("collision","deny","stop","correct"):
        with supervised_rename(browser,browser.path) as w:
            require(w.submit_text(command(OLD,CONFLICT if stage=="collision" else DRAFT))=="submitted","intent")
            if stage=="collision":
                wait_for(w,lambda s:s["status"]=="no_plan")
            else:
                old=identity(approval(w))
                if stage=="deny":
                    require(w.control.approve(old,approved=False)["accepted"],"denial")
                elif stage=="stop":
                    require(w.control.stop()["gate_closed"],"stop")
                else:
                    require(w.submit_text(command(OLD,FINAL))=="submitted","correction")
                    current=approval(w)
                    try:
                        w.control.approve(old,approved=True)
                    except ValueError as err:
                        require(str(err)=="stale_approval","unexpected refusal")
                        report["stale_rejected"]=True
                    else:
                        raise RuntimeError("old approval survived")
                    require(current["new_folder_name"]==FINAL and current["folder_name"]==OLD,"slot mismatch")
                    require(w.control.approve(identity(current),approved=True)["accepted"],"decision")
                    end=wait_for(w,lambda s:s["status"] in ("succeeded","blocked","cancelled"))
                    require(end["status"]=="succeeded","unsettled "+str(w.session.outcome))
            if stage!="correct":
                require(bar(browser.path)==initial and not browser.count,"unexpected mutation")
            report[stage]=w.host.view().status
    return report,initial


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        b=Browser(Path(tmp).resolve())
        try:
            b.invoke(b.start)
            report,before=trial(b)
        except Exception:
            if hasattr(b,"page"):
                print(b.invoke(lambda:b.page.locator("body").aria_snapshot())[:1000])
            raise
        finally:
            b.invoke(b.close)
            b.pool.shutdown()
        after=bar(b.path)
        src,=[x for x in before["children"] if x["name"]==OLD]
        dst,=[x for x in after["children"] if x["name"]==FINAL]
        require(before["guid"]==after["guid"] and b.count==1 and len(src["children"])==2
                and [x["guid"] for x in before["children"]]==[x["guid"] for x in after["children"]]
                and all(src[k]==dst[k] for k in ("guid","id","children"))
                and not any(x["name"] in (DRAFT,OLD) for x in after["children"]),"post-close verification")
        report.update(verified=True,ordered_children=2,save_starts=b.count,
                      synthetic_approval=True,name=dst["name"],source="offline Chrome on macOS")
        with Path(sys.argv[1]).open("x") as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
        print(report)
