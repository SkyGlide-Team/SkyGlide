# Data sources and collection plan

Use public sources for targeted development or external evaluation. Keep the central claim tied to independently collected demonstrations. A software license does not automatically cover images, websites, voices or downstream weights.

| Source | Adapter and intended use | Access boundary |
|---|---|---|
| [AgentNet](https://huggingface.co/datasets/xlangai/AgentNet) and [OpenCUA](https://github.com/xlang-ai/OpenCUA) | Inspect archived desktop episodes and map supported actions to timestamped role pairs. | AgentNet card lists MIT. Check artifact terms separately. Keep OS labels. |
| [OSWorld](https://github.com/xlang-ai/OSWorld) | VM tasks and outcome functions for an external benchmark. | Review OS image and task rights. Test only. |
| [Windows Agent Arena](https://github.com/microsoft/WindowsAgentArena) | Adapt Windows reset and independent checks. | Verify Windows licensing and infrastructure requirements. |
| [ScreenSpot](https://huggingface.co/datasets/rootsautomation/ScreenSpot) and [Pro mirror](https://huggingface.co/datasets/Voxel51/ScreenSpot-Pro) | Screenshot, text and region. Normalize box coordinates. No temporal evidence. | Mirrors need original rights review. Hold out from training. |
| [Mind2Web](https://github.com/OSU-NLP-Group/Mind2Web) | HTML and annotated web trajectories. Map role labels. | Check subset terms. Separate DOM-assisted results. |
| [WebArena](https://github.com/web-arena-x/webarena) | Self-hosted websites with resettable evaluation goals. | Check each site's data terms. Use test accounts. |
| [Saudi SADA22](https://huggingface.co/datasets/MohamedRashad/SADA22) | Speech, transcripts and dialect fields. Separate speakers where metadata permits. | Mirror shows CC BY-NC-SA 4.0. Check original terms and speaker rights. No task labels. |
| [MASSIVE](https://github.com/alexa/massive) | Arabic utterances with intents and slots. Map into development labels. | Confirm data terms separately from tooling. Domain mismatch expected. |
| [Track D](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/evaluation/track_d/README.md) | Saudi, mixed and MSA text. Keep answer key separate. | Development only. Prior errors informed the prompt. |

Where a specific data license remains unresolved, mark it **unverified** and block use for training until the owner records permission. Keep source, version, terms, consent, permitted purpose, expiry and deletion records.

## Collection

1. D requests independent permissions for local recording, event categories, narration, remote inference and future training. A stops on scope change. Use fictional values and a disposable profile.
2. A records elapsed time, redacted action category and before/after evidence. No raw keyboard streams. Review locally, purge revoked material and invalidate related evidence.
3. B labels interval, method, fixed versus variable steps, target and effect. Two people annotate independently. Keep uncertainty and failures.
4. C labels candidate choices and negative examples. D records corrections, overlap and negation with different speakers. Protect voice and literal names in restricted storage.
5. Partition by connected groups of users, sessions and derived clips before extracting frames. Reserve task families, applications and layouts for separate transfer tests. Aim at 60/20/20 development, validation and test, with separation taking priority. When data is scarce use leave-one-person-out development and a sealed prospective test.
6. Freeze split IDs, check near duplicates, log approved evidence digests and restrict access. Delete raw media after review unless separate retention was approved. Revisit retained data at 30 days.

## Proposed annotation examples

```json
{"episode":"e07","group":"g3","split":"dev","os":"windows","layout":"compact","clip":"local:e07","method":"menu","consent":"teaching_only"}
{"episode":"e07","t_ms":[350,780],"frames":[3,4,5,6],"role":"button","action":"invoke","before":"menu_closed","after":"menu_visible","evidence":"reviewed"}
{"episode":"e07","options":["p3","ASK","VERIFY"],"label":"ASK","cause":"duplicate_targets","commit":false,"oracle":"unchanged"}
{"episode":"e07","locale":"ar-SA","utterance":"لا خله مصادري","type":"modify","slot":"folder_name","value_ref":"synthetic_02","overlap":true}
```

These fictional JSONL records illustrate separate annotation types. They confer no runtime authority.
