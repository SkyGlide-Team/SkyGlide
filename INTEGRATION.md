# SkyGlide | Team integration kit v0.4

[Download the reviewed package](SkyGlide-Integration-Kit-v0.4.zip?raw=true) and extract it into a clean directory. Use a fresh Python environment.

## Setup and local checks

```sh
cd integration-kit
python -m pip install -r requirements.txt
python -B -m unittest discover
```

The local kit passed 67 tests with dependencies installed. Live desktop execution and model accuracy require separate evaluation.

## Where to start

| Task | File inside integration-kit |
|---|---|
| Review learning and adaptation | `docs/B.md` and `tracks/b_learning.py` |
| Inspect candidate formats | `catalog/candidates.json` and `examples/notebook02_candidates.synthetic.json` |
| Review planning and corrections | `tracks/c_planner.py` and `examples/pre_save_correction.json` |
| Test local skill retrieval | `tracks/skill_memory.py` and `test_memory.py` |
| Check evidence and limits | `docs/EVIDENCE.md` and `PRIVACY.md` |

Use synthetic examples. Keep recordings, credentials, live profiles, local databases and private evaluation data outside Git. Review proposed actions before execution.

**Archive SHA-256**

```text
670c76a7c1e99d13e019ced77a97e95425600f5201b38a83a1f805594e15fd08
```
