# When a training run is justified

**Default decision** · no additional training. The first learned artifact is a user-reviewed skill, stored outside the model weights. Prompt and retrieval improvements are cheaper to reverse and inspect. Never train on users' sessions by default.

| Stage | First intervention | Candidate adaptation after diagnosis | Proposed pilot unit |
|---|---|---|---|
| A targeting | Repair screen transforms, rank roles, collect missing-target cases | Freeze vision backbone and train a supported projection or LoRA layers of a permitted locator | 300 positive crops and 150 absent or duplicate cases |
| B timing | Align events, compare time windows with the same model and prompt | Small boundary classifier on lawful features before considering VLM tuning | 30–50 distinct demonstrations with annotated intervals |
| B extraction | Constrain output and compare example prompts | Qwen3-VL-2B/4B language-side attention adapters, freeze vision first | Reviewed interval, variables, fixed steps and postconditions |
| B+C retrieval | Scoping, exact aliases, hard negatives | Contrastive embedding update if top-k misses persist | 100 query/method triples with similar distractors |
| C decision | Fix missing candidates, compare dedicated choices | Small encoder classifier or LoRA on Qwen3-1.7B, map logits to permitted IDs | 200–500 independently adjudicated observations |
| C planner | Diagnose state coverage and search limits | Distill validated plans only with source rights. Keep independent checks. | Require multiple valid paths and held-out tasks before optimization |
| D intent | Text-only oracle versus ASR transcript, literal spans and corrections | Qwen3-1.7B adapter on synthetic intent deltas | 100–200 unseen-style Saudi development utterances plus separate test speakers |
| D audio | VAD, pronunciation, noise and microphone controls | Consider ASR adapters only if transcript errors dominate. Use licensed voices directly. | Paired waveform, reviewed transcript and corrected names |
| A+C+D verification and privacy | Tighten scope and invariant checks | No learned model owns approvals or definitive success | Negative controls per permission and state |

## Escalation gates

1. Freeze the split, baseline and failure taxonomy. Inspect development cases only. If a missing primitive or stale window explains a failure, repair the interface first.
2. Run no-example and few-shot prompts, then retrieval augmentation with identical test inputs. A candidate training trigger is a recurring error in at least three independent development sessions and a minimum of 20 clean examples of that error. This threshold organizes effort, not statistical proof.
3. With permitted weights and data try [LoRA](https://arxiv.org/abs/2106.09685) or [QLoRA](https://arxiv.org/abs/2305.14314). Start with rank 8 and 16 for supported attention projections, one epoch, microbatch 1, accumulation 8, fixed seed, capped length and validation after each epoch. Log trainable parameter count. Stop on safety regression. Repeat selected settings across three seeds before conclusions.
4. Promote only if the locked split shows improved joint success at the required safety level. Keep rollback by prompt, adapter and base revision. One new user preference normally creates a new skill version.

## Compute example

For a hypothetical 10M trainable adapter, FP16 parameters plus gradients and FP32 master weights and two Adam moments cost roughly 160 MB at 16 bytes per parameter. This excludes activations, base weights and buffers. Reserve a 24–48 GB lab GPU for short pilot runs. A long video may still overflow. Reproduce 20 optimizer steps first, measure peak, then shorten clips or reduce sequence length.

For 400 text examples, effective batch 8 and three epochs, 150 optimizer steps at an **assumed** 8 s/step take 20 minutes. With 30% overhead this is 0.43 GPU-hours. A longer visual pilot at an assumed 45 s/step would take 2.44 GPU-hours including overhead. At $0.89/hour these scenarios cost about $0.39 or $2.17 per run if they fit the quoted GPU. Multiply by seeds and configurations. They are not measured throughput.

Full supervised tuning updates every parameter and costs more memory. Behavior cloning can overfit trajectory order. Preference optimization needs reliable paired preferences. Reinforcement learning requires a resettable sandbox and independently validated rewards. Defer all four, and rule out foundation training from scratch for the proposed student budget. [PEFT reference](https://huggingface.co/docs/peft/main/en/developer_guides/quantization).
