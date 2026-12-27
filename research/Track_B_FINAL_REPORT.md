# SkyGlide — Track B Final Report

**Owner:** Lujain Alrushoud (Track B — AI Brain / Skill Learning)  
**Date:** 27 December 2026  
**Status:** Track B independent evaluation completed and scored by Track D; shared runtime/candidate acceptance remains separately tracked.  
**Scope:** Intent and skill recognition, parameter grounding, learning from demonstrations, semantic skill memory and evidence handoff. Track B does not claim ownership of Track A adapters, Track C orchestration or Track D independent scoring.

## 1. Executive summary

SkyGlide is an Arabic-first, multilingual, privacy-aware computer-use agent. Track B investigated how a vision-language model can learn a reusable skill from a demonstration and subsequently recognize a natural-language request, ground its parameters, retrieve a semantic skill and provide an evidence-linked plan to the shared runtime.

The research progressed from semantic grounding and action constraints to comparative VLM experiments, persistent skill memory, multilingual recognition, canonical skill handoff, and human-demonstration learning. The selected recognition configuration is NB18 V4 (Qwen3-VL-4B-Instruct). Its development validation achieved 9/10 complete cases; a separately tested guard achieved 10/10 but was not selected for the frozen evaluation. These are development results, not independent accuracy.

A joint C/D freeze is documented. The five-skill evaluation catalog, prompt, model revision, prediction policy and inference path remain locked. The 100-command blind evaluation (NB22) completed using frozen NB18 V4 and was independently scored by Track D: 87% skill recognition and 76% joint exact match. NB20 and NB21 are separate research experiments, not changes to the frozen catalog.

## 2. System design and responsibilities

```text
Human demonstration (video / chronological frame samples)
  -> VLM blind skill discovery
  -> parameters, semantic targets, effects, verification and uncertainty
  -> evidence audit and candidate review (Track B)
  -> independent ReviewedMeaning + compiler/capability gate (Track C, A)
  -> versioned semantic skill memory / registry
  -> multilingual user command -> intent, parameters, decision (Track B)
  -> reviewed plan + approval + guarded runtime (Track C / A)
  -> observed effect, verification and STOP (A / C)
  -> independent evaluation and user interaction (Track D)
```

The demonstration-learning and frozen recognition paths are distinct. A candidate, even when it has passed reference integrity checks, is not an executable capability. Runtime approval and independent verification are separate from semantic recognition.

### Canonical evaluation inventory (five skills)

All five parameter contracts are strings, required for a ready recognition decision. The original internal alias chrome_create_bookmark_folder maps to bookmarks.create_folder at integration boundaries.

| Skill ID | Required inputs | Evidence / acceptance scope |
|---|---|---|
| bookmarks.create_folder | folder_name | Chrome Bookmark Manager; original evidence and NB21 auxiliary human transfer |
| bookmarks.add_bookmark | bookmark_name, url | Chrome Bookmark Manager; exact literal URL and title |
| bookmarks.search | query | Chrome Bookmark Manager; exact verified result, no unnecessary write |
| files.create_folder | folder_name | Windows Explorer; approved folder_lab, exact path/count |
| files.find_file | filename | Windows Explorer; approved search_lab, exact file identity/scope |

The five NB19 candidate versions are v3. Their review drafts are digest-bound and independent approval is not implied. The rename-folder research candidate (NB20) is outside this frozen evaluation inventory; spreadsheet conditional formatting and dropdown candidates are research extensions, not part of the five-skill benchmark. Dropdown options remain an array of strings in its research contract.

## 3. Research results

### 3.1 UI action selection: NB11.4

Twelve same-task action tests per model (Google Sheets dropdown scenario). The reported latency is the benchmark's measured per-case latency, not an end-to-end UI or model-serving latency.

| Model | Passed / total | Accuracy | Reported mean latency (s) | Repeated actions |
|---|---:|---:|---:|---:|
| GUI-Owl-1.5-4B | 9/12 | 75.0% | 0.139 | 1 |
| MAI-UI-2B | 9/12 | 75.0% | 0.074 | 2 |
| Qwen3-VL-4B | 7/12 | 58.33% | 0.134 | 1 |

GUI-Owl and MAI-UI were tied on action accuracy; neither eliminated action repetition. This is a limited action-selection benchmark, not a general ranking of VLMs. Constrained action selection, semantic state checks and termination are needed in addition to raw model predictions.

### 3.2 Semantic memory and retrieval: NB12–NB13.5

- Three research skills passed the original persistent-memory integrity test. The later canonical registry contains five skills; the recovered SQLite memory is a reconstruction, not an intact original database.
- NB12 baseline retrieval passed 6/12 (50.0%); the improved development version passed 10/12 (83.33%) with zero false positives on that suite.
- A separate 24-command development comparison reported V2 17/24 (70.83%) and V3 24/24 (100%), zero false positives. These are small development evaluations, not the independent dataset.
- NB13 visual method transfer: 60% raw next-action accuracy; human-assisted goal success. A three-state controller test passed 3/3 (recover, continue, stop).
- MT03: nested-folder target verified visually in the requested parent, with history-assisted recovery; baseline termination failed. MT04: duplicate-prevention controller returned STOP_ALREADY_EXISTS without further execution. Both are supervised visual tests, not autonomous native-runner results.

### 3.3 Visual skill discovery: NB14–NB16

Four recordings were sampled into 16 frames each (64 total) and used for Qwen, InternVL and GUI-Owl discovery comparisons. Qwen described the relevant general task for each recording but misidentified UI/application details and the file-search intent in the fourth. InternVL and GUI-Owl also confused file search with unrelated actions; InternVL used incorrect references/parameter values in several outputs. Valid frame IDs alone do not establish correct semantic grounding.

NB14.2 tested six higher-resolution frames and few-shot guidance on file search. NB14.3 added OCR grounding: GUI-Owl recognized the exact filename skyglide-test-notes.txt and search intent, but the output format and application label still required review. No aggregate model accuracy for this four-recording discovery comparison is asserted without independent labels and a common rubric.

The subsequent handoff normalized reviewed candidates to the canonical skill IDs, scoped file skills, and linked evidence to original recording metadata. Five canonical skills passed the reported memory integrity checks. NB16/19/22 preserve the difference between visual observation, inferred operation and independently verified persisted state.

### 3.4 Frozen multilingual recognition: NB15–NB18

The 10-command development suite includes Saudi Arabic, MSA, English, mixed-language commands, missing parameters, ambiguous folders and unsupported intents.

| Configuration | Complete-case development accuracy | Evaluation status |
|---|---:|---|
| NB15 V1 | 7/10 (70%) | Development |
| NB15 V2 | 7/10 (70%) | Development |
| NB15 V3 (intermediate display) | 8/10 (80%) | Development |
| Selected V4 (fresh NB18 run) | 9/10 (90%) | Development only |
| Separate candidate guard | 10/10 (100%) | Development only; not frozen predictor |

The fresh NB18 validation finished successfully; the selected V4 is unchanged. The final missing case and small suite size mean that the 90% result is not a guarantee of real-world or independent performance. The 100-command evaluation is the primary independent recognition assessment.

### 3.5 Human Learn by Watching: NB20 and NB21 (excluded from NB18)

| Experiment | Learning evidence | Transfer evidence | Limitations |
|---|---|---|---|
| NB20: bookmarks.rename_folder | Human demonstration; extracted four semantic actions and two parameters; 16 sampled frames, 10 inference frames, seven valid cited indices; persistent memory and new Arabic parameter grounding passed | B human-assisted Chrome transfer: old-name count 1→0 and new-name count 0→1; A separate Windows lab verified preserved folder GUID, parent and ordered contents; C isolated shared-brain test reported at a1bd299 | B did not independently verify identity/contents in its own transfer; C test is isolated, not general runtime release |
| NB21: bookmarks.create_folder | Separate human demonstration; ten sampled frames; exact observed folder-name parameter, cited references valid; independent source postcheck exact direct-child count 1 | External computer-use-assisted transfer with a new name, Human Replay Review; visual direct-child count 0→1, dialog closed | Known skill, not novel discovery; no persisted Chrome profile before/after in transfer, not SkyGlide native execution |

NB20 is evidence of novel skill discovery and reuse under bounded, reviewed research conditions. NB21 supports cross-demonstrator method transfer for a known skill. Neither should be described as unrestricted autonomous computer use or as independent NB18 evaluation. C's a1bd299 test reports conversion, binding, storage/retrieval, re-use and exact-effect verification with safety gates in an isolated lab; it does not approve all five NB19 candidates for execution.

## 4. Evidence integrity and provenance

Track B's final acceptance addendum (304dc81) verifies 11/11 frozen NB18 file hashes and 13/13 NB19 package file hashes. It links 64 archived original sample-image digests for the four newer legacy recordings, and preserves the 16 NB20 and 10 NB21 archived sample digests (90 recorded sample digests in total). Four legacy source videos were rehashed against the evidence index. Image bytes were unavailable for independent rehashing; archived digests are not represented as newly verified PNGs. The original create-folder recording has timing references but no original extracted image hashes available; NB21 is a separate auxiliary source.

Five original recorder demonstration IDs and frame timings remain linked. Historical session IDs are null because they were not recorded. NB20/NB21 original recorder IDs remain null rather than invented. Legacy recorder labels and the reported human-operator correction are both preserved; A's provenance clarification is awaited where the two conflict.

## 5. Final joint freeze (NB18)

| Item | Frozen setting |
|---|---|
| Model | Qwen/Qwen3-VL-4B-Instruct |
| Exact model revision | ebb281ec70b05090aa6165b016eac8ec08e71b17 |
| Predictor | V4, unchanged; separate guard excluded |
| Retrieval | Full canonical catalog in prompt; no embedding retrieval |
| Generation | do_sample=false; max_new_tokens=256 |
| Quantization | 4-bit NF4; compute/model dtype float16 |
| Runtime | Python 3.13.18; torch 2.14.1+cu130; transformers 5.24.1; accelerate 1.16.0; bitsandbytes 0.51.0; huggingface-hub 1.33.0 |
| GPU in fresh development | Tesla T4 |
| Output policy | ready / clarify / unknown |
| Receipt | approved_final_freeze, 27 Dec 2026 |
| Reviewed manifest / policy | 947ec3e / e4023a6 |
| Final receipt commit | ab0826b387abd05154e7180f54ae2eb37c9337b4 |
| Integrity check | 11/11 frozen file hashes match |
| Independent data at freeze | Not received; no reference labels received |

Track D reported verification of 11/11 freeze hashes, 9/9 shared C files, 17/17 B unit tests and 8/8 D tests, and no direct normalized-text overlap against 179 development fingerprints. C confirmed the freeze. These checks concern provenance/compatibility and dataset overlap, not model accuracy. Joint approval applies only to recognition evaluation, not execution.

Known skill with incomplete parameters: retain its ID and confirmed partial values, decision clarify. Ambiguous app scope: clarify without inventing a skill. Unsupported intent: unknown. The frozen receipt and its file hashes are authoritative.

## 6. Independent evaluation — NB22 final results

**Protocol:** 100 commands; 80 known (16 per canonical skill), 20 unknown, across ar-SA, ar, en and mul. Track D holds reference labels and performs independent scoring. Track B receives only input rows using the approved intake contract and must not tune, retrain, change prompts/library, or selectively rerun failed cases.

Expected output columns:
```csv
case_id,predicted_skill,predicted_parameters_json,predicted_decision
```

Frozen runner (from the NB18 package, with matching runtime):
```bash
python run_blind_nb18.py --receipt nb18_final_freeze_receipt.json --blind-csv INPUTS.csv --output-dir OUTPUT
```

Follow the runner's documented flags and local model availability; verify hashes/runtime before inference. Return unscored predictions.csv and run_manifest.json to D. Keep independent inputs/labels out of public candidate artifacts.

| Final result | Value |
|---|---|
| Cases processed | 100/100; 0 invalid rows at export |
| Skill Recognition | 87% |
| Parameter Grounding | 79% |
| Decision Accuracy | 82% |
| Joint Exact Match | 76% |
| Saudi Dialect Exact Match | 82.5% |
| Unknown Recognition | 100% (20/20) |
| Decision distribution (predictions) | 54 ready, 19 clarify, 27 unknown |
| Execution success | Not measured in NB22 |
| Independent scorer report | [Track D NB22 results, commit 25d93a9](https://github.com/SkyGlide-Team/SkyGlide/tree/25d93a9/evaluation/track_d/reports/nb22) |

Track D reports five decision/parameter consistency violations counted as errors without modifying predictions. The reported parameter grounding denominator is not independently confirmed in this report; percentages are reproduced as supplied by Track D. Export validity (zero invalid rows) does not imply semantic correctness or policy consistency.

**Run provenance (SHA-256):**

| Artifact | SHA-256 |
|---|---|
| Original approved freeze receipt | `5f30d2815d51693f7ef0a71d5f2efdd0690c4d5d91b1f3aa76e05ea64a466980` |
| Blind input | `b9c4192f7f373b5d68f0edfbeb91ab41d6b09b6d73c4d1b343fd0712af9d9b9e` |
| Predictions | `b8e08ea82cb60031aa97427ce5c58640d656393b70c3afea66e7b6c53d640fd4` |
| Raw predictions | `9b41b8e0b98c37dd03c31f6e78992781e44a377a2c0166227ccd66b5c37a710e` |
| Diagnostics | `6ca0909d4c6342cf55dcbfef9125b6da5ed8bc7d75dab481df2919144869037b` |

The frozen runner completed with return code 0 and status blind_predictions_complete. The local original receipt SHA-256 matches the run manifest. Track D has requested the original receipt for independent hash verification. No post-evaluation model, prompt, catalog, or prediction modifications are claimed. NB20/NB21 remain separate.
 
## 7. Candidate final acceptance and ownership

All five NB19 v3 candidates are documented with digest-bound semantic review drafts; they remain execution-blocked until independently accepted. NB20's isolated compiler test has its own separate scope.

| Candidate | Remaining acceptance evidence / dependency | Owner |
|---|---|---|
| bookmarks.create_folder | Independent ReviewedMeaning; exact persisted parent and delta or explicitly approved bounded NB21 alternative | C; A for runtime evidence |
| bookmarks.add_bookmark | Published capability; persisted before/after exact title and literal URL delta; ReviewedMeaning | A/C |
| bookmarks.search | Capability; zero/partial/multiple result checks and independent exact result identity; ReviewedMeaning | A/C |
| files.create_folder | Approved folder_lab; separate select/fill/confirm approval; exact path/count; STOP partial_creation; distinguish observed from inferred | A/C |
| files.find_file | Approved search_lab; exact identity/scope, zero/partial cases, no Enter on ambiguity, optional Enter separately approved | A/C |

Track B supplies the evidence index, corrections and semantic review drafts, and assists integration when needed. Track A owns native/adapters capability proof; Track C owns ReviewedMeaning, compiler/registry/runtime release, and shared session integration; Track D owns blind dataset/scorer and user interaction. No B-only report can sign off the other tracks' responsibilities. Track D reports successful NB20 Windows rename, correction, stale-approval rejection and STOP checks with automated test approvals. Execution of the compiled B candidate in the shared path still requires review; these checks do not establish autonomous Learn by Watching acceptance.

## 8. Final closure checklist

- [x] Consolidate research results and model comparison.
- [x] Canonical five-skill inventory; persistent memory; evidence handoff.
- [x] Document NB20/NB21 separately from NB18.
- [x] Obtain joint C/D freeze and verify frozen file hashes.
- [x] Provide candidate-specific evidence and limitations in the acceptance addendum.
- [x] Receive D unlabeled input and verify intake.
- [x] Complete frozen V4 inference; D received predictions and scored all 100 cases; record output hashes.
- [x] Receive D's independent scoring and populate Section 6.
- [ ] Record C's independent review and A/C shared Windows safety/acceptance status or explicitly document outstanding blocked skills.
- [ ] Record source-demonstration identity/provenance clarification if available; otherwise retain null and describe limitation.
- [x] Attach final independent scorer reference. If shared runtime approval is outstanding, retain explicit scope limitations.

**Closure criterion:** Independent results are reproducible and scored by D, frozen artifacts remain unchanged, scope and limitations are explicit, and shared execution approval is only claimed for capabilities actually accepted by A/C. If a dependency remains pending at submission, report it as pending rather than claiming completion.

## 9. Evidence references

- [Track B research branch / artifacts](https://github.com/SkyGlide-Team/SkyGlide/tree/track-b-research-v06/research) — NB11.4 model CSV, NB12 retrieval, NB13 method tests, NB14/NB15 checkpoints and evidence packages.
- [C decision policy e4023a6](https://github.com/SkyGlide-Team/SkyGlide/tree/e4023a6/integration/track_c_review)
- [Reviewed freeze manifest 947ec3e](https://github.com/SkyGlide-Team/SkyGlide/commit/947ec3e)
- [Approved freeze receipt ab0826b](https://github.com/SkyGlide-Team/SkyGlide/commit/ab0826b387abd05154e7180f54ae2eb37c9337b4)
- [NB20 evidence commit b410e0e](https://github.com/SkyGlide-Team/SkyGlide/commit/b410e0ef770889919a3c2ac174069bcfcce9808b)
- [A independent NB20 Chrome rename evidence](https://github.com/SkyGlide-Team/SkyGlide/blob/24b07ba202d24b4b0ec2dd04821bdd3202900766/docs/NB20_CHROME_RENAME_EVIDENCE.md)
- [C isolated NB20 and candidate final acceptance a1bd299](https://github.com/SkyGlide-Team/SkyGlide/blob/a1bd299/docs/track_c/FINAL_ACCEPTANCE.md)
- [B final acceptance source index 304dc81](https://github.com/SkyGlide-Team/SkyGlide/commit/304dc81)
- [D v0.4 validator update 92d9ef3](https://github.com/SkyGlide-Team/SkyGlide/commit/92d9ef3)

**Prepared by Track B.** The development and demonstration results above come from saved artifacts and reported experiment outputs; external team checks are attributed to their respective tracks. Independent scoring is complete; outstanding shared runtime acceptance and source-provenance limitations remain explicit.
