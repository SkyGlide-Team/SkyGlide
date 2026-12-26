#!/bin/bash
# Run from the isolated C worktree root with a fresh output directory.
set -euo pipefail
out=$1
mkdir "$out"
out=$(cd "$out" && pwd)
lab=evaluation/track_c/live
mkdir "$out/a" "$out/results"
git rev-parse HEAD > "$out/results/commit.txt"
git archive 423e6b9212e3a252ebce201c3e5e9fe39916454b skyglide vendor/localdive/src | tar -xf - -C "$out/a"
python3.11 -m venv "$out/env"
py="$out/env/bin/python"
"$py" -m pip install -r integration/track_c_review/requirements.txt mlx==0.33.0 mlx-vlm==0.8.6 \
    transformers==5.24.1 playwright==1.66.1 huggingface-hub==1.33.0
"$py" -m pip check
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONPATH="$PWD:$PWD/$lab:$out/a:$out/a/vendor/localdive/src"
"$py" - "$out" <<'PY'
import sys
from pathlib import Path
from huggingface_hub import snapshot_download
from local_eval import SOURCES
for lane,(repo,rev) in SOURCES.items():
    snapshot_download(repo,revision=rev,local_dir=Path(sys.argv[1])/lane,token=False,max_workers=2,
        allow_patterns=["*.json","*.txt","*.model","*.jinja","*.safetensors"])
PY
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
for lane in qwen deixis owl; do
    "$py" "$lab/local_eval.py" --lane "$lane" --weights "$out/$lane" \
        --frames "$out/frames" --output "$out/results/$lane-live.json"
    if [ "$lane" != deixis ]; then
        "$py" "$lab/inspection_eval.py" --lane "$lane" --weights "$out/$lane" \
            --output "$out/results/$lane-inspection.json"
    fi
done
"$py" -m zipfile -c "$out/Chrome-MLX.zip" "$out/results"
"$py" -m zipfile -t "$out/Chrome-MLX.zip"
shasum -a 256 "$out/Chrome-MLX.zip"
