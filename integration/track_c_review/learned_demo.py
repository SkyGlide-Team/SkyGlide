"""Run a selected NB20 plan in real, offline, disposable Chrome only."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

from chrome_transfer import (Browser, OLD, CONFLICT, bar, rename_source, RenameApprovalRequest,
    supervised_rename, command, approval, identity, wait_for)
from learned_rename import ALIAS, RELEASE, load_lab, bind, route, require


class LabBrowser(Browser):
    """A's RenameRuntimePort controls one approved compound operation.
    Generate its UI steps from the retrieved method, checking each read afresh.
    """
    failure=None

    def rename_folder(self,*args,**kwargs):
        try:
            return super().rename_folder(*args,**kwargs)
        except Exception as exc:
            self.failure=exc
            raise

    def rename(self,path,old,new,checks):
        require(path==self.path and self.check(),"wrong Chrome profile")
        registry,binding=self.active
        slots=self.workflow.slots
        refs=dict(binding.slots)
        require((slots.resolve(refs["folder_name"]),slots.resolve(refs["new_folder_name"]))==(old,new),
                "wrong slot binding")
        parent,src=rename_source(path,old,new)
        scope=(parent["guid"],src["guid"])
        require(scope==checks["expected_scope"],"wrong source")
        row=self.role("row",old)
        more=row.get_by_role("button",name="More actions for "+old,exact=True)
        item=self.role("menuitem","Rename")
        dialog=self.role("dialog","Rename folder")
        # Chrome exposes the editor through a slotted shadow host. Verify
        # its enclosing accessible dialog independently of locator ancestry.
        field=self.role("textbox","Name")
        save=self.role("button","Save")
        controls={"more":more,"rename":item,"name":field,"save":save}
        row.wait_for()
        facts={"unique":refs["folder_name"]}
        original=route(binding,registry,facts,1)
        require(tuple(original)==binding.operators,"planner diverged from reviewed method")
        self.plan=[s.transition_id for s in original]
        for index in range(len(original)):
            step=route(binding,registry,facts,index+2)[0]
            require(step==original[index],"method changed")
            op=step.action
            target=controls[op.target]
            target.wait_for(state="visible")
            def start():
                require(self.check() and target.count()==1 and target.is_enabled(),"target changed")
                root,current=rename_source(path,old,new)
                require(root["guid"]==scope[0] and current==src,"scope drift")
                if op.target in ("name","save"):
                    require(dialog.count()==1 and dialog.is_visible(),"rename dialog lost")
                if op.target=="save":
                    req=RenameApprovalRequest(uuid4().hex,self._window_id,*scope,old,new)
                    require(field.input_value()==new and checks["approve"](req),"stale approval")
                require(not checks["cancelled"](),"cancelled")
                if op.type=="type_text":
                    require(field.input_value()==old,"wrong editor")
                    target.fill(slots.resolve(op.arguments["text"]),timeout=1200)
                elif op.type=="click":
                    if op.target=="save":
                        self.count+=1
                    target.click(timeout=1200)
                else:
                    raise ValueError("unknown capability")
                return True
            require(binding.start(registry,start),"revoked skill")
            self.trace.append(op.target)
            if op.target=="more":
                item.wait_for()
                facts={"menu":refs["folder_name"]}
            elif op.target=="rename":
                dialog.wait_for()
                field.wait_for()
                require(field.input_value()==old,"wrong editor")
                facts={"editor":refs["folder_name"]}
            elif op.target=="name":
                require(field.input_value()==new and save.is_visible(),"wrong field")
                facts["typed"]=refs["new_folder_name"]
            elif op.target=="save":
                dialog.wait_for(state="hidden")
                self.role("row",new).wait_for()
        end=monotonic()+10
        while monotonic()<end:
            data=bar(path)
            found=[x for x in data["children"] if x["name"]==new]
            if len(found)==1 and not any(x["name"]==old for x in data["children"]):
                require(data["guid"]==scope[0] and all(found[0][k]==src[k] for k in ("guid","id","children")),
                        "folder identity changed")
                return
            sleep(.12)
        raise RuntimeError("unverified Save")


def run(archive,query,release,final,rehearse):
    with TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        registry,caps,record,info=load_lab(archive,root/"method.db",query,release=release)
        require(final not in {OLD,CONFLICT,"مسودة أولى",""} and '"' not in final and
                all(ord(ch)>=32 for ch in final) and len(final)<90,"use a fresh synthetic name")
        browser=LabBrowser(root/"profile")
        browser.trace=[]
        tests={}
        try:
            browser.invoke(browser.start)
            browser.invoke(browser.add,CONFLICT)
            until=monotonic()+10
            while sum(x["name"]==CONFLICT for x in bar(browser.path)["children"])!=2:
                require(monotonic()<until,"ambiguous test setup failed")
                sleep(.15)
            before=bar(browser.path)
            for case,source,target in (("missing","No such folder",final),("ambiguous",CONFLICT,final),
                                       ("collision",OLD,CONFLICT),("stop",OLD,final),("correction",OLD,"مسودة أولى")):
                with supervised_rename(browser,browser.path) as w:
                    browser.workflow=w
                    require(w.submit_text(command(source,target))=="submitted","intent refused")
                    if case in {"missing","ambiguous","collision"}:
                        wait_for(w,lambda s:s["status"]=="no_plan")
                    else:
                        prior=approval(w)
                        stale=bind(registry,caps,record,w)
                        if case=="stop":
                            require(w.control.stop()["gate_closed"] and not stale.current(registry),"STOP")
                        else:
                            require(w.submit_text(command(OLD,final))=="submitted","correction refused")
                            current=approval(w)
                            require(not stale.current(registry),"old slots survived")
                            try:
                                w.control.approve(identity(prior),approved=True)
                            except ValueError as exc:
                                require(str(exc)=="stale_approval","unexpected refusal")
                            else:
                                raise RuntimeError("stale approval accepted")
                            require((current["folder_name"],current["new_folder_name"])==(OLD,final),"wrong preview")
                            browser.active=(registry,bind(registry,caps,record,w))
                            print("Reviewed method",record.template.skill_id,"•",OLD,"→",final,flush=True)
                            if not rehearse and input("SAVE or STOP: ").strip()!="SAVE":
                                w.control.stop()
                                raise RuntimeError("operator stopped")
                            require(w.control.approve(identity(current),approved=True)["accepted"],"expired approval")
                            outcome=wait_for(w,lambda s:s["status"] in ("succeeded","blocked","cancelled"))
                            if browser.failure:
                                raise RuntimeError("method stopped at "+str(browser.trace)) from browser.failure
                            require(outcome["status"]=="succeeded","no verified settlement")
                    tests[case]=w.host.view().status
                    if case!="correction":
                        require(not browser.trace and not browser.count and bar(browser.path)==before,"unexpected change")
        finally:
            browser.invoke(browser.close)
            browser.pool.shutdown()
        after=bar(browser.path)
        src,=[x for x in before["children"] if x["name"]==OLD]
        dst,=[x for x in after["children"] if x["name"]==final]
        require(before["guid"]==after["guid"] and browser.count==1 and len(src["children"])==2
                and [x["guid"] for x in before["children"]]==[x["guid"] for x in after["children"]]
                and all(src[k]==dst[k] for k in ("guid","id","children"))
                and not any(x["name"] in (OLD,"مسودة أولى") for x in after["children"]),"post-close mismatch")
        return dict(provenance=info,registry_reopened=True,skill=record.template.skill_id,scope=caps.scope_id,
                    reviewed_by=record.reviewer,plan=browser.plan,method=browser.trace,cases=tests,
                    save_starts=browser.count,stale_binding_rejected=True,stale_approval_rejected=True,
                    same_parent=True,ordered_children=2,same_identity=True,verified_after_close=True,
                    requested_name=final,synthetic_approval=rehearse,backend="Offline Chrome UI via Playwright and A RenameRuntimePort")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--select",default=ALIAS)
    p.add_argument("--release",required=True)
    p.add_argument("--new",default="مشاريع Review ٤٢")
    p.add_argument("--rehearse",action="store_true")
    a=p.parse_args()
    with a.output.open("x") as out:
        result=run(a.archive,a.select,a.release,a.new,a.rehearse)
        json.dump(result,out,indent=2,ensure_ascii=False)
        print(result["cases"],result["method"])
