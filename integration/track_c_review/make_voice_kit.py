"""Assemble a private, source-pinned supervised D voice handoff. No keys."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from subprocess import check_output
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
SHA = "1cad683e7d115f76df31374e4c29f9a2a5f657e912d8991724f6be49cc03be5e"
FILES = {
    "a": ["skyglide", "tests/test_runtime.py", "vendor/localdive/src", "vendor/localdive/LICENSE"],
    "c": ["intelligence", "tests/track_c/fixtures", "evaluation/track_c/fixtures/intent_catalog.v1.json",
          "integration/track_c_review/requirements.txt"],
    "draft": ["integration/contracts/v04_draft"],
    "d": ["track_d","tests/track_d/test_privacy_gate.mjs","tests/track_d/test_startup_cancel.mjs"],
}
VERIFY = '''
from hashlib import sha256
from pathlib import Path
import json
def verify(root):
    manifest = json.loads((root/"manifest.json").read_bytes())
    if manifest["commits"] != PINS or manifest["source"] != SHA:
        raise ValueError("unexpected versions")
    actual = {file.relative_to(root).as_posix():sha256(file.read_bytes()).hexdigest()
              for name in PINS for file in (root/name).rglob("*") if file.is_file()}
    if actual != manifest["files"]:
        raise ValueError("changed kit. Extract into a clean folder and use -B")
    return manifest["commits"]
'''


def build(source, output):
    head = check_output(["git","rev-parse","HEAD"],cwd=ROOT).decode().strip()
    refs = json.loads(check_output(["git","show",head+":integration/track_c_review/pins.json"],cwd=ROOT))["refs"]
    PINS = dict(a=refs["review/3"],c=head,d=refs["review/2"],draft=refs["review/5"])
    data=source.read_bytes()
    if sha256(data).hexdigest()!=SHA:
        raise ValueError("wrong D handoff")
    files={}
    for key,paths in FILES.items():
        tree=check_output(["git","archive","--format=zip",PINS[key],*paths],cwd=ROOT)
        with ZipFile(BytesIO(tree)) as z:
            for f in z.namelist():
                if not f.endswith("/"):
                    files[key+"/"+f]=z.read(f)
    with ZipFile(BytesIO(data)) as z:
        for name in z.namelist():
            if name.endswith("/") or name.endswith((".json",".md")):
                continue
            if "d/"+name in files:
                raise ValueError("D code already upstream, review before overlay")
            files["d/"+name]=z.read(name)
    # Keep D coordinator and media paths byte-exact. Adapt only the runner's
    # worktree checks to immutable source exports, before importing dependencies.
    runner="d/tests/track_d/run_shared_voice_windows.py"
    text=files[runner].decode("utf8").replace("\r\n","\n")
    text=text[:text.index("def pinned(")]+"PINS="+repr(PINS)+"\nSHA="+repr(SHA)+"\n"+VERIFY+text[text.index("def main():"):]
    text=text[:text.index("    pinned(a,")]+'''    root = Path(__file__).resolve().parents[3]
    require((a,c)==(root/"a",root/"c"), "Unexpected roots")
    verify(root)
'''+text[text.index("    require(args.chrome.is_file()"):]
    text=text.replace('"a":"1b38422","c":"e4023a6"', '"commits":PINS,"source":SHA')
    if "pinned(" in text or "e4023a6" in text:
        raise ValueError("unexpected D runner")
    compile(text,runner,"exec")
    files[runner]=text.encode()
    manifest=dict(commits=PINS, source=SHA, files={k:sha256(v).hexdigest() for k,v in files.items()})
    with ZipFile(output,"x",ZIP_DEFLATED) as z:
        for name,content in files.items():
            z.writestr(ZipInfo(name),content,compress_type=ZIP_DEFLATED)
        z.writestr(ZipInfo("manifest.json"),json.dumps(manifest,sort_keys=True))
        z.writestr(ZipInfo("verify.py"),"PINS="+repr(PINS)+"\nSHA="+repr(SHA)+"\n"+VERIFY+
                   "\nprint(verify(Path(__file__).resolve().parent))\n")
        z.writestr(ZipInfo("VOICE.md"),check_output(["git","show",head+":integration/track_c_review/VOICE.md"],cwd=ROOT))
    print(sha256(output.read_bytes()).hexdigest(), output)


if __name__=="__main__":
    build(*map(Path,sys.argv[1:]))
