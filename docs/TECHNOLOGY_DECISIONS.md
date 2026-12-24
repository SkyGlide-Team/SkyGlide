# Architecture decisions

These are recommendations for review. Scores are engineering priors, not benchmark results. Grade 1–5 for safety and locality (35%), ease for four maintainers (25%), latency (20%) and extensibility (20%). Weighted sum is out of five. Lack of a native consent or STOP path vetoes a choice regardless of score.


|Architecture|Safety|Ease|Latency|Extension|Score|
|---|---|---|---|---|---|
|Local modular host + optional workers|5|4|4|5|4.55|
|Single synchronous desktop loop|4|5|2|2|3.45|
|Distributed service per track|3|1|2|5|2.70|
|Cloud-first client/server|2|3|2|4|2.65|
|Fully local with all models resident|5|2|2|3|3.25|

In-process events decouple producers without extra network hops. A local-first data policy and hybrid inference are complementary. Move a provider into a separate service only after measuring contention, isolation or hardware needs.

## Alternatives for learning and planning

| Alternative | Strength | Cost or limitation | Verdict |
|---|---|---|---|
| Macro / fixed state machine | Cheap deterministic baseline | Coordinates and global workflow assumptions break on changed UI | Use for comparison and safety states |
| In-context demonstrations | Immediate few-shot adaptation | Repeated video cost, context pressure, no durable review | Use during extraction |
| Retrieval plus constrained program synthesis | Typed slots, inspectable method and testable effects | Capability and schema engineering | First learning design |
| Hierarchical skill composition | Reuse subtasks and alternate methods | Cycle handling and version dependencies | Add after two independent skills transfer |
| Behavioral cloning or video-to-policy | Learn action selection from trajectories | Label volume, distribution shift, uncertain adherence | Defer until a repeated measurable error |
| LLM-only / tool calling | Flexible semantic proposals | Latency, invalid arguments, no intrinsic authority | Matched reactive baseline |
| Symbolic search | Traceable preconditions and costs | State explosion, brittle missing facts | Keep bounded baseline for now |
| Neural ranking plus search | Fast decisions on short lists, search for complex goals | Extra calls can increase total time | Measure in shadow mode |
| Learned latent or predictive world model | Could anticipate longer effects | Data, compute and calibration load | Defer. Never use predictions as proof |

## Representation choices

- A skill is reviewed **data** with a typed operator graph and stable version. Expose a narrow tool interface for invoking a reviewed ID. Do not execute generated source. A state machine controls task lifecycle, and an embedding only ranks candidates.
- SQLite with versioned rows handles a small single-host library. Add a separate vector index only if exhaustive scoring misses the measured lookup budget. A graph database becomes useful when cross-skill traversal dominates. No such workload is established yet.
- Track current facts in a scoped event projection. A scene graph helps with nested UI identities. Probabilistic beliefs may express uncertainty under partial views. Neither a dense scene graph nor calibrated probabilities are required to handle a single verified folder. Re-evaluate after duplicate or partially hidden controls become the dominant error.

[Proposed ADRs](decisions/README.md) · [Model evidence](MODEL_SELECTION.md)
