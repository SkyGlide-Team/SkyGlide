#!/bin/bash
# Run at repository root with the pins fetched. No access to user profiles.
set -euo pipefail
unset PYTHONPATH HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1
lab=evaluation/track_c/live
mkdir "$1"
work=$(cd "$1" && pwd)
out=$work/results
mkdir "$work"/{a,d,rename,results}
git rev-parse HEAD > "$out/commit.txt"
git archive 24b07ba202d24b4b0ec2dd04821bdd3202900766 skyglide vendor/localdive/src | tar xf - -C "$work/a"
git archive 754811a08e3bc87da4914c8eba9731a689a3a3c5 track_d | tar xf - -C "$work/d"
git archive d9fc96a57479ad6f40956d382f34371f0ab16ede skyglide vendor/localdive/src integration/nb20_rename | tar xf - -C "$work/rename"
python3.11 -m venv "$work/mlx"
python3.11 -m venv "$work/torch"
py=$work/mlx/bin/python
actor=$work/torch/bin/python
"$py" -m pip install -r integration/track_c_review/requirements.txt mlx==0.33.0 mlx-vlm==0.8.6 \
    transformers==5.24.1 playwright==1.66.1 huggingface-hub==1.33.0
"$actor" -m pip install torch==2.6.0 torchvision==0.21.0 transformers==4.51.3 qwen-vl-utils==0.0.8 \
    accelerate==1.1.1 pillow==11.2.1 numpy==1.26.4 huggingface-hub==0.30.2 av==18.1.1 safetensors==0.8.0
"$py" -m pip check
"$actor" -m pip check
git clone --filter=blob:none --sparse https://github.com/microsoft/GUI-Actor.git "$work/actor-code"
git -C "$work/actor-code" sparse-checkout set src
git -C "$work/actor-code" checkout --detach 23f27214d5043bc79dce3523af030364aadc4a0e
export PYTHONPATH="$PWD:$PWD/$lab:$work/d:$work/a:$work/a/vendor/localdive/src"
"$py" - "$work" <<'PY'
from actor_eval import MODEL,REV
from local_eval import SOURCES
from huggingface_hub import snapshot_download
from pathlib import Path
import sys
sources = dict(SOURCES, actor=(MODEL,REV),
               q8=("mlx-community/Qwen3-VL-8B-Instruct-4bit","defcdea7cc7a4b0858fea563cbbce171d328e457"))
for key,(repo,rev) in sources.items():
    path=snapshot_download(repo,revision=rev,token=False,max_workers=2,
        allow_patterns=["*.json","*.txt","*.model","*.jinja","*.safetensors"])
    (Path(sys.argv[1])/key).symlink_to(path,target_is_directory=True)
PY
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for split in dev test; do
    "$py" "$lab/qualify_vision.py" "$split" "$out" render
    for lane in qwen deixis owl q8; do
        "$py" "$lab/qualify_vision.py" "$split" "$out" "$lane" "$work/$lane"
    done
    PYTHONPATH="$work/actor-code/src" PYTORCH_ENABLE_MPS_FALLBACK=1 \
        "$actor" "$lab/qualify_vision.py" "$split" "$out" actor "$work/actor"
done
"$py" "$lab/matched.py" dev "$out/refined.jsonl" CDE "$work/qwen"
"$py" "$lab/matched.py" test "$out/heldout.jsonl" ABCDE "$work/qwen"
"$py" "$lab/matched.py" transfer "$out/ordering.jsonl" ABCDEF "$work/qwen"
PYTHONPATH="$work/rename:$work/rename/vendor/localdive/src:$PYTHONPATH" \
    "$py" "$lab/chrome_transfer.py" "$out/chrome-transfer.json"
"$py" "$lab/stream_trial.py" --cycles 4 "$work/deixis" "$out/stream-before.json"
"$py" "$lab/stream_trial.py" --cycles 14 --content --stall "$work/deixis" "$out/stream-after.json"
"$py" "$lab/summarize.py" "$out" > "$out/summary.json"
"$py" -m zipfile -c "$work/qualification.zip" "$out"
"$py" -m zipfile -t "$work/qualification.zip"
shasum -a 256 "$work/qualification.zip"
open -R "$work/qualification.zip"
