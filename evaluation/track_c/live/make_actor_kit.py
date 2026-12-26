"""Four authored Chrome views, point scorer and MIT inference sources."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
from zipfile import ZipFile, ZIP_DEFLATED

from actor_eval import SOURCE, REV, HERE


def git(root,*args):
    return check_output(["git",*args],cwd=root)


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("actor",type=Path)
    p.add_argument("frames",type=Path)
    p.add_argument("output",type=Path)
    args = p.parse_args()
    manifest = dict(c=git(HERE,"rev-parse","HEAD").decode().strip(),actor=SOURCE,weights=REV,sha256={})
    files = ["__init__.py","constants.py","inference.py","modeling_qwen25vl.py","trainer.py"]
    with ZipFile(args.output,"x",ZIP_DEFLATED) as kit:
        def add(name,data):
            manifest["sha256"][name] = sha256(data).hexdigest()
            kit.writestr(name,data)
        for name in ("actor_eval.py","T4.md"):
            add(name,git(HERE,"show","HEAD:evaluation/track_c/live/"+name))
        for name in ("cases.json","missing.png","dialog.png","moved.png","closed.png"):
            add(name,(args.frames/name).read_bytes())
        for name in ("LICENSE",*("gui_actor/"+f for f in files)):
            add(name,git(args.actor,"show",SOURCE+":"+("" if name=="LICENSE" else "src/")+name))
        kit.writestr("manifest.json",json.dumps(manifest,indent=2))
    print(sha256(args.output.read_bytes()).hexdigest(),args.output)
