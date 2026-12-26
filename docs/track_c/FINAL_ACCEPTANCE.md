# Supervised release status

**Qualified for a supervised Mac demonstration.** No additional Track C development is required for that scope. The [product audit](PRODUCT_READINESS.md) describes what a new user still cannot do. The original release and draft PR #6 remain unchanged.

[Rehearsal](../../integration/track_c_review/REHEARSAL.md) · [Complete revisions and SHA256 values](../../integration/track_c_review/evidence/rc-rehearsal.json) · [Integration checks](../../integration/track_c_review/README.md)

## Release evidence

| Item | Result | Remaining gate |
|---|---|---|
| Source integration | 353 software tests passed, one Windows UIA skip on Mac. Additional local HTTP and scenario scripts completed. | Recheck any source changes against [the pins](../../integration/track_c_review/pins.json). |
| Mac package | Two clean Python environments. The second run passed all six modes in order, including 12 Node checks. Dependencies and structured outcomes matched. | Use a foreground test window and run the commands sequentially. |
| [Chrome AX](../../integration/track_c_review/evidence/mac.json) | On macOS 26.7.1 and Chrome 159.0.8154.113, disk checks found 0, 1, 0, 0 and 1 Saves for denial, approval, cancellation, STOP before Save and correction. Only revision 2 saved the correction. | Synthetic approvals and transcript replay. Review exact AX aliases with A. |
| Recording and sampled inference | Earlier capture decoded 81/81 silent frames. The independent AVFoundation rehearsal checks decoded 90 frames in 11.25 s and 84 in 10.5 s, one video track and no audio. A separate stream trial accepted 12 hints from 144 frames. | No native video model inference. No capture during voice. |
| [Learned rename](../../integration/track_c_review/evidence/nb20.json) | [A second name](../../integration/track_c_review/evidence/nb20-rc.json) also succeeded. The later rehearsal used the interactive SAVE prompt, answered by the test agent. | Lab release only. Human source identity and production approval remain open. |
| [Calculator](../../integration/track_c_review/evidence/calculator.json) | Two AX tasks returned 11 and 21. Correction changed the operator and rejected a stale step. | Custom numeric grammar and display reader. |
| [Windows](../../integration/track_c_review/WINDOWS.md) | Software preflight passed. Original joint report failed. | A must return three Chrome, five joint Explorer and seven A-only Explorer cases in one original report. |
| [Voice](../../integration/track_c_review/VOICE.md) | Four Node scripts, text replay and trusted HTTP controls passed from the handoff. | D must return four consented live audio reports with verified disk effects and local STOP. |

The first rehearsal recording lost window authorization. No partial video remained. The exact trigger is unknown. An isolated retry and a fresh sequential run passed without relaxing any guard. The [capture host](../../integration/track_c_review/mac_focus.py) accounts for a specific 66×20 same-process overlay only after AX and workspace checks agree. It never authorizes input. Chrome 159 exposed Organize as a popup and Bookmarks Bar with different capitalization. [The AX adapter](../../integration/track_c_review/mac_bookmarks.py) normalizes those two exact controls.

## Windows diagnostic history

The old report used C e4023a6, A 423e6b9, D draft 6146725 and interaction 8936957. Chrome passed 3/3. Explorer failed before the first creation. A identified an idle heartbeat gap. A 24b07ba includes 1b38422. A later sequence passed both STOP cases then lost foreground before correction. Correction, unique search and ambiguous search passed separately. They cannot be pooled.

C a7a6ce6 rechecks the host after blocking UIA reads, avoids repeated refresh during planning and audits each port start and revision. Foreground loss still blocks execution. [A separate preflight fix](https://github.com/SkyGlide-Team/SkyGlide/commit/2b82eb18f8091e9e8fe9a700864032d77473fbdb) spaces synthetic timestamps on coarse clocks. Its six stream checks passed on Mac in isolation. This fix is outside the official kit and needs Windows verification. Do not patch the distributed ZIP. The official Windows kit pairs C a7a6ce6 and A 24b07ba with D 54361e6 and draft 92d9ef3. The voice kit uses the same A/C and D interaction revisions with the private audio overlay. The runner checks exported source hashes. Windows and Voice rebuilds matched all members, with ZIP times differing.

## B candidate decisions

The [closeout check](../../integration/track_c_review/closeout.py) links NB16, NB19 v3, semantic reviews, addenda and timing records. B's [source index](https://github.com/SkyGlide-Team/SkyGlide/commit/304dc81) supplies 64 historical sample hashes, 16 NB20 and 10 NB21 references. Its checksums matched. Pixel bytes and missing session identities were not recovered. All five NB19 releases remain blocked. A related supervised fixture does not approve its research candidate.

| Candidate | Minimum outstanding evidence or capability |
|---|---|
| bookmarks.create_folder | Four operations align. B must establish parent and persisted delta or an attested NB21 alternative, frame hashes and semantic review. C must verify the version-to-wire mapping. |
| bookmarks.add_bookmark | B must verify literal URL and persisted change. A needs a published executable add capability. |
| bookmarks.search | A needs an authorized search capability and UI checks for zero, partial and ambiguous results. Keep focus, fill and verification distinct. |
| files.create_folder | B must separate inferred steps from observed evidence. A/C/D need joint approval traces and partial creation evidence. |
| files.find_file | Verify result identity, zero and partial cases, and joint execution. Optional Enter requires separate approval and is forbidden on ambiguity. |

NB20 uses one reviewed template digest outside the five-skill library. The source remains pending team approval. [Compilation](../../integration/track_c_review/learned_rename.py) links the prediction and sampled frame references. The [runner](../../integration/track_c_review/learned_demo.py) reopens SQLite, retrieves an Arabic alias and binds D slots. It preserves the three-dot menu, Rename, Name and Save method through A's separate rename port. Missing, duplicate and conflicting names refuse execution. The corrected name persists once with the same folder identity, parent and ordered children. This uses offline Chrome through Playwright. Original video pixels and session ID were not independently attested. NB21 remains assisted evidence.

## Freeze and release control

C verified B objects 947ec3e and ed21e98. Later research at c011977 left NB18 unchanged. All 11 manifest files and nine common C fingerprints matched. D reported zero exact normalized matches against 179 exclusion fingerprints. C did not inspect the independent commands. Keep the [policy](../../integration/track_c_review/decision_policy.py) and [configuration](../../integration/track_c_review/decision_lock.json) at e4023a6. [B recorded joint approval](https://github.com/SkyGlide-Team/SkyGlide/blob/99c9ecc/research/nb18_final_freeze_receipt.json) for NB18 V4 recognition only. The confirmation hash, all 11 pinned file hashes and nine C fingerprints match. [Independent results](https://github.com/SkyGlide-Team/SkyGlide/blob/99c9ecc/research/Track_B_FINAL_REPORT.md) remain pending. B runs recognition and D scores without repairing predictions.

The Mac release at 52cfd82 pins A 24b07ba, isolated rename d9fc96a, B c011977, D bbd79b2 and draft a343d79. D's privacy updates did not change the supervised contract. A byte-identical Mac rebuild passed. The private rehearsal archive SHA256 is `a90f176b8cbdb2383d2415434a9714d2ebcc83bd488a32936bdd6efda56e1285`.

Before release, inspect upstream differences, review the separate rename extension and obtain D's versioned voice source. Recheck affected packages and scenarios. Keep acceptance evidence and private media separate. Release integration needs team approval.
