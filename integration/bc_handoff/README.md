# Track B → Track C handoff (v0.3 unchanged)
- `SkyGlide_Contracts_v0.3.json`: byte-identical existing team fixture; validate Skill messages.
- `operations.json`: exact operation plans, explicitly flags native A coverage vs C fixtures vs schema only.
- `chrome_bookmarks_capabilities.json`: A's actual manifest (blob 7f9b3c3f72dbe3c4c5b75deb5cc3ac69d1c7a0fb); only Chrome bookmark folder operations.
- `example_folder_skill.candidate.json`: authored schema example, not video-derived or approved. Replace demonstration ID and frame evidence with real sanitized media evidence. No raw values, coordinates or invented effects.
- Internal schemas: ReviewedMeaning (C/human reviewed semantic evidence, not B's wire output) and CapabilityProfile (A authority).
- For B's research-04.1 candidate: retain original candidate envelope and sanitized ordered frame hashes; C uses exact digest plus human-reviewed meaning, then `SkyGlideBrain.compile_and_register_skill`. No auto approval. Internal dynamic binding is implemented; arbitrary research skills are **not** dispatched through the fixed v0.3 WireSession. A/D need no schema changes for the existing folder path; additional workflows must get real capability and evidence adapters before native execution.

B should send a real recording-derived candidate with actual frame indices, parameter types, semantic target role/name, observable effects and uncertainties. If unsupported, keep candidate; do not manufacture an approved v0.3 plan.
