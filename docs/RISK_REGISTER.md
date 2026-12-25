# Risk register

Qualitative priors for likelihood / impact, H high and M medium. The three largest threats to a defensible demo are an executor with only one possible route, missing native proof and stale permission during correction. Address them before tuning models.


|Risk|L/I|Owner|Detect|Mitigate|Fallback or test|
|---|---|---|---|---|---|
|Unverified Save and duplicate write|M/H|A+C|Missing after state|Persist unresolved marker, reconcile artifact|Hold and ask, count ≤1 Save|
|Input race or correction latency|H/H|C+D|Late dispatch after onset|Local epoch and atomic recheck|Latch STOP, no accepted cancel followed by commit|
|Grounding on wrong control|H/H|A|Duplicate match, DPI drift|Verify window, scope and transforms|Disable visual action, no cross-scope effect|
|Capture permission lost|M/H|A+D|Stream gaps or OS denial|Revalidate revocable grant|Stop and purge staging, no new frames|
|Privacy leak or injected instructions|M/H|D|Synthetic secret marker or requested privilege|Mask and forbid authority from screen text|Block outbound and execution, zero markers|
|Model hallucinates a step|H/H|B+C|Missing evidence or primitive|Constrained decoding and digest review|Candidate stays inert|
|Temporal ambiguity|H/M|B+A|Missing click or frame gap|Preserve context around events|Human review, label uncertain segments|
|Wrong skill choice|M/H|B|Near-tied methods|Apply owner and scope filters|Ask explicitly, no silent substitution|
|Stale state|H/H|A+C|Changed focus or revision|Short-lived observations|Refresh before another proposal|
|Unsupported action or app|H/M|A+C|Capability mismatch|Publish versioned operation set|Stop with reason, no blind click|
|Voice latency or echo|H/M|D|High p95 or false onset|Playback reference and local pause|Push to talk or text, STOP remains responsive|
|Arabic names changed|H/H|D|Exact span mismatch|Keep literal spans in local slots|Clarify, never commit a paraphrased name|
|VRAM exhaustion|H/M|B+C|Worker OOM or long queue|Shorter input, batch one, serial models|Smaller worker, host remains usable|
|API loss, price or version drift|M/H|C+D|Timeout, schema error or budget alert|Pin versions and run canary|Hold, no silent data transfer|
|Mac parity|H/H|A|AX role absent on hardware|Reserve device early|Document blocker and separate denominators|
|Interface drift|M/H|All|Contract fixture fails|Dual version validation|Pin tested pair and reject mixed payload|
|Locked database on Windows|M/M|C|Cleanup raises WinError 32|Close connections in fixtures|Run from fresh scratch, no clean claim until suite passes|
|Weak data or leakage|H/H|B|Same user or clip spans splits|Frozen group manifest and deduplication|Collect fresh cases, exclude invalid split|
|Overstated research claim|H/H|B+C|Single route succeeds without video|Matched two-route intervention|Report bounded integration only|
|Scope overrun|H/H|All|Week two lacks any vertical slice|Time-box new providers|Cut second app first, retain outcome oracle|

Block native experiments on unexpected external transfer or an uncontrolled write. Retain only a sanitized reproduction. A release requires review of residual risks, rollback steps and evidence links. [Schedule and cuts](IMPLEMENTATION_ROADMAP.md).
