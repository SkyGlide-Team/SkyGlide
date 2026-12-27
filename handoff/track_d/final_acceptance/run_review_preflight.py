"""Rehearse ONLY the older reviewed V2 candidate offline, in a disposable copy.
This is NOT an official release verifier or native runner; never launches Chrome.
"""
import argparse, hashlib, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path

KIT_SHA="d6b1abdb53ea30a1f9df4afa67251f5402a6a4b3fcb19b46264b8b7dcd9411bf"
PATCH_SHA="7e4c1250cd686e95f67bb8ad3e3243bf570696b4d3770f60b7d64a6de86efc20"
PINS={"a":"24b07ba202d24b4b0ec2dd04821bdd3202900766",
      "c":"a7a6ce6a955785ee0a48e8a6bbccd2b2e22a6c71",
      "d":"54361e62e5ba09732359e19b4448c174d4ff6c4b"}
NODE_TESTS=["test_transcript_first.mjs","test_shared_voice_audio_only.mjs",
            "test_supervised_voice_startup.mjs","test_privacy_gate.mjs","test_startup_cancel.mjs"]

def digest(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kit",type=Path,required=True)
    p.add_argument("--patch",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--skip-latency",action="store_true",help="Do not remeasure 100 tasks; report it as not run")
    args=p.parse_args()
    if args.report.exists():p.error("choose a fresh report filename")
    result={"scope":"offline review candidate only","artifact_commit":"b74d7f2",
            "native_requested":False,"official_release_accepted":False,
            "pins":PINS,"stages":{},"passed":False}
    stage="input_hashes"
    env=dict(os.environ)
    # No provider credential is needed for the exact pinned software checks.
    for key in ("GEMINI_API_KEY","GOOGLE_API_KEY","GOOGLE_APPLICATION_CREDENTIALS"):env.pop(key,None)
    env["PYTHONDONTWRITEBYTECODE"]="1";env["PYTHONUTF8"]="1"
    def run(label,argv,cwd):
        nonlocal stage
        stage=label;print("\n==",label,flush=True)
        subprocess.run([str(x) for x in argv],cwd=cwd,env=env,check=True,timeout=600)
        result["stages"][label]="PASS"
    try:
        data=args.kit.read_bytes()
        if digest(data)!=KIT_SHA:raise ValueError("unexpected original kit hash")
        patch=args.patch.read_bytes().replace(b"\r\n",b"\n")
        if digest(patch)!=PATCH_SHA:raise ValueError("unexpected V2 patch hash")
        result["stages"][stage]="PASS"
        result["kit_sha256"]=KIT_SHA;result["patch_sha256_lf"]=PATCH_SHA
        with tempfile.TemporaryDirectory(prefix="skyglide-offline-review-") as td:
            root=Path(td); kit=root/"kit";kit.mkdir()
            # Verified exact archive; only extract into a disposable directory.
            with zipfile.ZipFile(args.kit) as z:z.extractall(kit)
            observed=json.loads((kit/"manifest.json").read_bytes())["commits"]
            if observed!=PINS:raise ValueError("unexpected source pins")
            patchpath=root/"v2.patch";patchpath.write_bytes(patch)
            d=kit/"d"; py=sys.executable
            run("original_manifest",[py,"-I","-B",kit/"verify.py"],kit)
            run("patch_check",["git","apply","--check","--ignore-space-change",patchpath],d)
            run("patch_apply",["git","apply","--ignore-space-change",patchpath],d)
            run("node_regression",["node","--test",*[f"tests/track_d/{x}" for x in NODE_TESTS]],d)
            run("eventhost_software",[py,"-B","-X","utf8","tests/track_d/check_shared_voice.py","--a-root","../a","--c-root","../c"],d)
            if args.skip_latency:result["stages"]["manual_arm_latency"]="NOT_RUN"
            else:
                latency=root/"latency.json"
                run("manual_arm_latency",[py,"-B","-X","utf8","tests/track_d/measure_input_freeze.py","--a-root","../a","--c-root","../c","--report",latency],d)
                measured=json.loads(latency.read_bytes())
                result["manual_arm_latency"]=measured
                if measured.get("completed_trials")!=100 or measured.get("failed")!=0 or measured.get("save_starts")!=0:raise ValueError("unsafe or incomplete latency result")
                if not measured.get("target_met"):result["stages"]["manual_arm_latency"]="TARGET_NOT_MET"
            result["passed"]=all(v in {"PASS","NOT_RUN"} for v in result["stages"].values())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        result["stages"][stage]="FAIL";result["failure_class"]=type(exc).__name__
        print("Preflight stopped; no native action attempted.",file=sys.stderr)
    with args.report.open("x",encoding="utf8") as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps(result,indent=2))
    return 0 if result["passed"] else 1

if __name__=="__main__":raise SystemExit(main())
