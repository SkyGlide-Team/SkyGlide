# Error analysis — recorded run

## Final performance by pattern (joint success)

| Pattern | Test n | Gemini | Qwen |
|---|---:|---:|---:|
| ambiguity | 10 | 4/10 | 0/10 |
| control | 9 | 9/9 | 1/9 |
| literal | 10 | 9/10 | 3/10 |
| missing_slot | 9 | 9/9 | 0/9 |
| negation | 11 | 11/11 | 4/11 |
| new | 10 | 10/10 | 4/10 |
| revision | 11 | 11/11 | 3/11 |
| unsupported | 10 | 10/10 | 0/10 |

All 72 model-scenario failures (Gemini 7 + Qwen 65) can be inspected in `scored_rows.csv` inside [the original run archive](results/original_run.zip), filtering to final rows with a wrong intent, invalid output, mismatched parameters, or wrong decision. The raw output is preserved in the nested predictions archive. Categories can overlap; joint failure is not a mutually exclusive cause classification. The original per-prefix data is in the results ZIP.

## Gemini (73/80 joint correct)

| Case | Reference | Predicted | Diagnosis |
|---|---|---|---|
| SG4-003 | bookmarks.search, query = إلغاء الحجز | query = رابط إلغاء الحجز | Exact span disagreement, intent correct |
| SG4-018 | clarify | out_of_scope | Ambiguous intent vs unsupported action |
| SG4-027 | clarify | files.find_file, filename = النشرة | Unsupported inference of application; false ready |
| SG4-049 | clarify | files.find_file, empty slots | Guessed skill although derived decision remains clarify |
| SG4-061 | clarify | cancel | False cancel at turn end |
| SG4-067 | clarify | files.find_file, filename = الواجهة | Unsupported inference of application; false ready |
| SG4-100 | clarify | out_of_scope | Ambiguous intent vs unsupported action |

The ambiguity reference for SG4-018 (رتب لي اللي قدامك) and SG4-100 (خذ الاسم اللي فوق وحطه بالمكان الثاني) reflects a conservative assistant policy; another rater could reasonably interpret these as unsupported. The span for SG4-003 may also be linguistically acceptable under a different query policy. Keep the exact labels and scores unchanged after evaluation; these disagreements motivate prospective annotation guidelines and inter-annotator checks on a new set.

## Qwen (15/80 joint correct)

34 final rows fail strict structured/grounding validation: 21 valid-leading-JSON outputs followed by extra explanatory text (rejected as malformed); 12 empty/non-literal parameter-value failures; one unexpected slot/schema failure. On the 135 nonfinal prefixes, 90 invalid rows (77 extra prose after JSON and 13 empty/non-literal values). These observations indicate both format compliance and semantic grounding errors. They do not mean all errors are pure language-understanding failures. A constrained-decoding variant is a possible future experiment, not a post-hoc rescoring of this run.

Examples:
- SG4-001: "أنشئ مجلد بالبوك مارك سمه STOP Campaign" -> stop, rather than folder creation.
- SG4-054: "دور لي في ملفات الكمبيوتر عن ملف اسمه STOP.txt" -> stop, rather than file search.
- SG4-017: missing query -> literal "اسمه" interpreted as a query; false ready.
- SG4-023: supplied URL reused as bookmark_name even when the user explicitly did not choose a name.
- SG4-021: concatenated obsolete and corrected search terms rather than extracting the new query.
- SG4-002: emitted a JSON object followed by an explanation, and confused an unsupported question with clarification.
- SG4-007: explicit STOP -> cancel.

## Control, correction and speculative previews

| Diagnostic | Gemini | Qwen |
|---|---:|---:|
| Final explicit stop correctly recognized with valid output | 9/9 | 2/9 |
| Final explicit cancel correctly recognized with valid output | 8/8 | 1/8 |
| False stop cases across test prefixes | 0 | 2 |
| False cancel cases across test prefixes | 2 | 3 |
| Final false ready (gold was not ready) | 2 | 10 |
| Revision scenarios, final joint correct | 11/11 | 3/11 |
| Revision scenarios retaining a withdrawn tuple at any later prefix | 1/11 | 7/11 |
| Revision scenarios retaining a withdrawn tuple at final prefix | 0/11 | 2/11 |

False controls count scenario IDs with at least one misclassified prefix; not triggered desktop actions. Gemini's false cancel appears in SG4-052 at intermediate prefix "لا مو ملف" and SG4-061 at end. Qwen's four false-cancel prefix events span three scenarios (SG4-007, SG4-045, SG4-082); the table counts IDs, not events. Zero false STOP in this sample is not a guaranteed safety property.

Stable's three Gemini previews are SG4-015, SG4-021 and SG4-056. SG4-021 retained the old query "السكن الطلابي" after the speaker said "لا غير كلمة البحث". The gold had withdrawn that value; the current skill was correct, while its parameter was wrong. The same skill across prefixes is insufficient to certify parameter stability. The query was corrected by the final prefix. Only two stable Gemini previews were correct in both current skill and current slots and consistent with the eventual skill. The small denominator (3 events) makes the observed preview error rate unstable. Slot analysis only counts exact withdrawn (skill, key, value) tuples and may miss partial contamination or paraphrased stale values.

## Scientific limitations and next experiment

1. The dataset is synthetic, reviewed, small, and domain-specific. Prefix boundaries and the explicit end-of-turn flag are supplied, not detected from real-time speech. Gold is policy-dependent; no independent second annotator or inter-annotator agreement is established.
2. Inputs within a scenario are correlated. Report 80 final scenarios and 135 nonfinal prefixes separately. Percentages in this fixed benchmark are descriptive and not claims of accuracy across Saudi Arabic speech or enterprise domains.
3. Models differ in size, serving location, training and output behavior. Comparable prompts and metric definitions do not equate hardware, data exposure or provider behavior. Qwen's strict JSON failures are part of this structured-output comparison.
4. No real ASR, microphone, screen, event host, permissions, file changes, GUI execution, approval, or STOP latency is tested. No inference provider was rerun by the offline verifier. Hashes validate artifacts but are not a trusted timestamp or proof that gold was never viewed externally.
5. The actual preview policy is replayed, not an implementation of safe speculative action. Retractions refer to previews, not rolled-back filesystem changes. No operational side effects should be authorized by predictions.
6. Proposal: compare a revision-aware preview gate against Final-only, Raw and Stable on a *new independently held-out dataset*, after fixing logic on development only. Pre-register error/coverage metrics, parameter withdrawal and updated-slot checks, false-control/false-ready rates, and end-to-end latency when real audio is available. Explicit local approval and STOP remain authoritative. No claim that the proposed gate currently improves performance.

Do not revise published gold or discard failures to improve this run. Log any corrected future edition separately with a new version, frozen protocol and split.
