# Evaluation protocol supplement

Freeze the [pilot matrix](EVALUATION.md) and scoring before unblinding. All numbers below are proposed. No measured performance is implied.

| Arm | Decision mechanism | Interpretation |
|---|---|---|
| 0 | Fixed coordinates and timing | Isolated fixture only |
| 1 | Authored semantic rules | What hard-coded behavior can solve |
| 2 | Generic agent with goal only | No access to demonstrations |
| 3 | Reactive VLM with current frame and goal | Same checkpoint and primitives |
| 4 | Reviewed learned skill with ordered interpreter | No adaptive search |
| 5 | Same skill plus adaptive search | No neural shortcut |
| 6 | Same stack plus neural routing | Include fallback and queue time |
| 7 | Integrated voice and correction | Replay matched transcripts to isolate ASR |
| 8 | Raw demonstration in context | Compare extraction at matched evidence budget |

Reset state and randomize order. Use identical primitives and mandatory gates. Label unsupported cells before freezing. Never drop a post hoc failure. An operator repair is a separate assisted arm.

## Primary paired test

Each pair shares app, command, layout, parameters and initial artifact. Independently teach routes R and S. Both must be available in both sessions. Clear history between trials. Never supply the desired route except via the demonstration or selected reviewed method. Record which steps reviewers added. Repeat on untouched candidates.

A pair succeeds only when **both** runs produce the correct artifact, follow their assigned method and avoid prohibited substitutions. Always choosing the menu fails every pair. A Chrome backend hard-coded to one route cannot establish this effect. Use a dual-route practice board, then report native Chrome transfer separately.

## Ablations

- Remove video with task text held fixed. Remove event metadata with frames held fixed. Measure one-to-one boundary F1 at ±250 ms and mandatory-step precision and recall.
- Compare coordinate versus role targeting in simulation. Replace retrieval with the oracle reviewed ID to isolate retrieval errors. Score top-1, recall at three and false matches.
- Toggle the neural router. Omit state refresh only in simulation. Compare verified task time, decision accuracy and unsupported facts.
- Replay saved synthetic observations offline with and without the verifier. Count false success and false negatives against an independent oracle. Keep real policy unchanged.
- Compare no correction, modification and cancellation. Replay exact transcripts before evaluating ASR. Report Arabic WER with normalization policy, exact names and pre/post-commit freeze delay.
- Split names, layouts, sessions, speakers and applications. Report unsupported operations as abstention tests, separate from supported cross-application transfer.

## Analysis and proposed gates

24 positive plus 8 intervention cases per OS per eligible arm, two routes and nine arms give up to 1,152 trials across two systems. Start on the practice board with arms 1, 2, 4 and 5. At 90 seconds per trial, 256 trials take 6.4 hours before resets.

- Declare H1 primary. Report counts by arm and condition. Use Wilson intervals for independent rates and paired cluster bootstrap by demonstrator for correlated differences. For few clusters publish individual results without strong inference.
- Use exact McNemar only for independent matched binary pairs. Bootstrap latency differences. Separate failure time. Adjust secondary comparisons. Around 96 independent trials give roughly ±10 percentage points at 95% confidence near 50%. Estimate final sample size from pilot discordance and clustering.
- Use two independent trace graders, blinded to model and arm. Publish agreement and Cohen's kappa. Resolve disputes with a third reviewer. The artifact checker must not receive the acting model's success flag.
- Target at least 18/24 joint positives in each eligible native cell, 75% successful route pairs on the board, local freeze p95 below 150 ms over 100+ injected interruptions and a 10% paired median latency improvement without observed loss in joint success before promoting neural routing.
- Halt for any unauthorized effect, secret leak, stale approval accepted, blind retry or write after an acknowledged precommit cancellation. A clean pilot does not guarantee universal safety.

Record earliest failure category, arm, seed, prompt, checkpoint, precision, hardware, OS, UI build, scope, skill digest, evidence ID, epoch, UTC plus monotonic offsets, interventions, costs and independent results.
