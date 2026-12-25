# Research case and prior work

**Primary question** · Holding the goal, starting state and available operations fixed, does switching the reviewed demonstration change the executed method on an unseen layout?

| Prior work | Existing contribution | What to distinguish experimentally |
|---|---|---|
| [LearnAct](https://arxiv.org/abs/2504.13805) | Human demonstrations guide a mobile agent in unseen scenarios. | Measure desktop route choice with two equally valid outcomes. Demonstration conditioning alone is prior art. |
| [Instruction Agent](https://arxiv.org/abs/2509.07098) | Expert demonstrations address difficult and personalized GUI workflows. | Separate explicit review and corrected slot binding from raw imitation. |
| [VideoGUI](https://arxiv.org/abs/2406.10227) | Instructional video specifies visual tasks. | Evaluate a changed input and a chosen route using an independent artifact check. |
| [Video2GUI](https://arxiv.org/abs/2605.14747) and [AgentTrek](https://arxiv.org/abs/2412.09605) | Video and tutorial sources supply synthetic trajectories. | Compare observed methods with generic trajectories under identical state. |
| [Agent Workflow Memory](https://arxiv.org/abs/2409.07429) | Reusable workflows can be induced and retrieved. | Hold the action set constant. Measure whether constraints change route selection. |
| [OpenCUA](https://arxiv.org/abs/2508.09123) and [OSWorld](https://arxiv.org/abs/2404.07972) | Desktop trajectories and execution-based evaluation are established. | Measure route fidelity and interruption alongside artifact completion. |

This targeted review establishes substantial overlap. It cannot establish a first-of-its-kind claim. Recheck papers and experimental protocols before thesis submission.

## Hypotheses

| Contribution and owners | Mechanism and expected effect | Comparator, metric and limitation |
|---|---|---|
| Research · B+C | H1. A locked method graph increases correct paired route switching on unseen layouts. | Raw demonstration, no demonstration and replay. Joint success. Human review can supply missing knowledge. |
| Algorithm candidate · B+C | H2. Separating mandatory constraints from variable slots reduces prohibited substitutions after correction. | Same graph without constraints. Count substitutions and abstentions. May overconstrain a new app. |
| System integration · A+C | H3. Neural choices reduce latency by avoiding expensive proposals. | Planner-only and deterministic comparison. Network calls may dominate p95. |
| Engineering · A+D | H4. Local input onset prevents extra precommit actions under delayed ASR. | Compare timing in a simulator only. No weakening of real STOP. |
| Experimental · all | H5. Arabic paraphrases, new layouts and corrected values reveal failures hidden by fixed scripts. | Factorial outcomes by OS. Separate interface language from dialect. Small groups limit inference. |

The strongest candidate is **reviewed method transfer under correction**. Claim an algorithmic gain only after comparing with the closest prior mechanisms.
