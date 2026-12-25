# Model selection register

[Stage recommendations](MODELS.md) · [Resource estimates](HARDWARE_AND_COMPUTE.md) · [Study design](EVALUATION.md)

**Shortlist first.** Every row is a trial recommendation. Start with the leftmost candidate in the shortlist for the model comparison. Existing deterministic or human baselines remain active in production-sensitive paths. No benchmark winner is declared. A trial of an API requires explicitly approved evidence. For workloads with no justified remote path the safe hosted choice is none.


|Stage|Trial order|Device or private GPU|Low resource|Hosted|Control / fallback|Measure|
|---|---|---|---|---|---|---|
|B Video understanding|VL4,VL2,Flash|VL4|VL2|Flash|Manual clip review|Per-step evidence and compute|
|B Temporal segmentation|VL2,VL4,Flash|VL2|VL2|Flash|Timestamped change peaks|Boundary F1, missed transitions|
|B Demonstration interpretation|VL4,VL2,Flash|VL4|VL2|Flash|Reviewed action labels|Correct role and effect|
|B Skill compiler input|VL4,Q4,Flash|VL4|Q4|Flash|Typed validator|Valid reviewed steps, block on gaps|
|B Embeddings|E5,QE,BGE|E5|E5|No remote need|Exact aliases|Recall at 3|
|B+C Retrieval|E5,BGE,QE|E5|E5|No remote need|App filter then ask|Method top-1 and abstention|
|A Target|Deixis,VL2,TARS,Omni|Deixis|Deixis|Flash crop trial|UIA or AX, ask|Wrong-target rate|
|A OCR|Tess,Easy,PP|Tess|Tess|Flash crop trial|Native text, ask|Character error by script|
|C Fast choice|GD,Q1,NB,NF|NB on lab|Q1|GD|Planner or hold|Wrong action and total time|
|C Planning|Q4,VL4,Flash|Q4|Q1|Flash|Bounded search|Compliant verified tasks|
|C State inference|VL4,VL2,Flash|VL4|VL2|Flash|Observed facts|False fact promotion|
|A+C Verification aid|VL2,VL4,Flash|VL2|VL2|Flash|Exact effect or unknown|False completion|
|D Intent|VL4,Q1,Flash|VL4|Q1|Flash|Typed form or ask|Literal exactness|
|D ASR|ASR6,WS,ASR17|ASR6|WS|Live trial|Text|Saudi names and latency|
|D TTS|Piper,MMS,Live|Piper|Piper|Live|Text status|Intelligibility|
|D Duplex|Duplex,Persona,Moshi|Persona lab|No proven offline fit|Duplex|Live turn-taking|Speech overlap and freeze time|
|D Sensitive entity aid|GL,PII,NER|GL|NER English only|Never offload raw|Block by default|Secret recall and canaries|

## Checkpoint cards and sizing

The link gives the developer, exact identifier, access and applicable terms. Open weights may have conditions. **Unverified — requires investigation or benchmarking** applies to every missing parameter count, provider architecture, unlisted context limit, Saudi dialect result, native build, load time, latency and peak allocation. Do not infer Arabic speech quality from text support. For all rows use released weights first, with no training. [Training triggers](TRAINING_STRATEGY.md).

**Budget notation** · Approximate checkpoint GB / initial total working-memory probe in GB at batch one. The plus sign excludes projector or nonquantized layers. Probe ranges are reservations for an experiment, not measured minimums. Use the file manifest to obtain actual disk bytes. For FP16 on CPU allow an FP32 expansion where needed.

| Route | OS, SDK and machine | Context budget and cost |
|---|---|---|
| P | Windows and Mac CPU candidate via native library, Transformers, ONNX or CTranslate2. No dedicated VRAM planned. Verify binaries per architecture. | Use one crop, 256-token label or 10 s audio segments initially. Local CPU time only. |
| L | Windows CPU or Apple Silicon Metal, compatible GGUF and projector required for llama.cpp. Original Transformers checkpoint is a separate path. | One request, start with 2048 text tokens plus vision budget. No provider bill on device. |
| G | Windows and Mac act as clients to a compatible CUDA worker. Ranges below are VRAM. Allow 16–32 GB host RAM and staged downloads. | Short context initially. Measure with actual vision tokens. Charge by GPU uptime. |
| H | Both desktop clients via trusted API proxy. Google proprietary terms, undisclosed parameters, no local checkpoint or model VRAM. | Budget per token or session. [Pricing and examples](HARDWARE_AND_COMPUTE.md). |


### VL4 to TARS

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**VL4** [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)|Apache-2.0|4B VLM · ordered video, image, text|G 2+ / 6–12 NF4|D text development|T4 evidence extract, 12 frames tested. Long sequences costly.|
|**VL2** [Qwen/Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct)|Apache-2.0|2B VLM · image, clip, text|L 1+ / 4–8 Q4|Trial|Smaller sampler. Verify visual projector and clip order.|
|**Flash** [gemini-3.1-flash-lite](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite)|API|Multimodal · 1,048,576 input|H|Trial|Hosted extraction comparator. Disclosure and quotas.|
|**Deixis** [eschatialabs/Deixis-0.8B-GGUF](https://huggingface.co/eschatialabs/Deixis-0.8B-GGUF)|Apache-2.0|0.8B visual locator · image and phrase|L 0.4+ / 2–4 Q4|Trial|Small crop trial. Check projector and scaled coordinates.|
|**TARS** [ByteDance-Seed/UI-TARS-1.5-7B](https://huggingface.co/ByteDance-Seed/UI-TARS-1.5-7B)|Apache-2.0|7B GUI VLM · image and text|G 14 / 18–28 BF16|Trial|Specialized UI localization. Heavy. Disable free actions.|

### Omni to GD

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**Omni** [microsoft/OmniParser-v2.0](https://huggingface.co/microsoft/OmniParser-v2.0)|Mixed components|Detector plus captioner · image|G unknown / probe 12–24|Trial|Parse icons, then match labels. Use MIT icon_detect_v3, original detector is AGPL-3.0.|
|**E5** [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small)|MIT|`118M encoder · text|P 0.47 / 1–2 FP32|Multilingual trial|Cheap cosine retrieval. Query/passage prefixes required. 512 tokens.|
|**QE** [Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)|Apache-2.0|0.6B embedding · text|P 1.2 / 2–4 FP16|Multilingual trial|Instruction-conditioned retrieval. Test 256-token descriptions.|
|**BGE** [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3)|MIT|`568M encoder · text|P 2.3 / 3–6 FP32|Multilingual trial|Dense or hybrid retrieval. More indexing cost.|
|**GD** [gemini-decision-2](https://aistudio.google.com/docs/models/gemini-decision-2)|API|Choice scores · text and media, 262144 input|H|Trial|Bounded options, no generated output tokens. Network cost.|

### NB to ASR6

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**NB** [nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16)|OpenMDW 1.1|8B decision · text|G 17 / 24+ BF16|Trial|Dedicated ranking, Ampere+ server. No pixel evidence in Freefall adapter.|
|**NF** [nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4)|OpenMDW 1.1|8B decision · text|G 7.09 / 16+ NVFP4|Trial|Freefall default for nemotron. Native FP4 requires Blackwell.|
|**Q1** [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B)|Apache-2.0|1.7B causal LM · text|L 0.85+ / 2–5 Q4|Trial|Bounded JSON comparison, no visual input. Profile short context.|
|**Q4** [Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B)|Apache-2.0|4B causal LM · text|L 2+ / 4–8 Q4|Trial|Generate a plan over IDs. Validate every transition.|
|**ASR6** [Qwen/Qwen3-ASR-0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B)|Apache-2.0|0.6B ASR · audio|G 1.2 / 3–6 FP16|Arabic listed|Small acoustic baseline. Try CPU separately.|

### ASR17 to Live

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**ASR17** [Qwen/Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)|Apache-2.0|1.7B ASR · audio|G 3.4 / 5–9 FP16|Arabic listed|Larger transcription comparison. Higher load.|
|**WS** [openai/whisper-small](https://huggingface.co/openai/whisper-small)|Apache-2.0 card|244M ASR · audio|P 0.49 / 1–3 FP16 weights|Arabic multilingual|Multilingual checkpoint, not .en. Segment with local VAD.|
|**Piper** [rhasspy/piper-voices/tree/main/ar/ar_JO/kareem/medium](https://huggingface.co/rhasspy/piper-voices/tree/main/ar/ar_JO/kareem/medium)|Check voice terms|Kareem medium · text to audio|P unknown / probe 1–2|Jordanian target|ONNX voice. Verify redistribution separately.|
|**MMS** [facebook/mms-tts-ara](https://huggingface.co/facebook/mms-tts-ara)|CC BY-NC 4.0|36.3M VITS · text to audio|P 0.15 / 1–2 FP32|Arabic target|Research speech baseline. Restrict commercial use.|
|**Live** [gemini-live-1](https://aistudio.google.com/docs/models/gemini-live-1)|API|Live turn-taking · audio and visual, 131072 input|H|Saudi trial|Multilingual and tools. Test interruptions and names.|

### Duplex to Easy

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**Duplex** [gemini-live-duplex-1](https://aistudio.google.com/docs/models/gemini-live-duplex-1)|API|Full duplex · audio and 1 fps vision|H|English optimized|Overlap on v1beta. English optimized. Verify regional endpoint.|
|**Moshi** [kyutai/moshiko-pytorch-bf16](https://huggingface.co/kyutai/moshiko-pytorch-bf16)|CC BY 4.0|`7B speech dialogue|G 14+ / probe 24+ BF16|English comparator|Audio overlap control only, no native desktop vision.|
|**Persona** [nvidia/personaplex-7b-v1](https://huggingface.co/nvidia/personaplex-7b-v1)|NVIDIA Open Model|7B speech dialogue|G 14+ / probe 24+ BF16|English comparator|Full-duplex research control. Check access and audio setup.|
|**Tess** [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast)|Apache-2.0 repo|LSTM OCR · ara + eng files|P unknown / probe 1–2|Arabic pack|CPU text from approved crop. Needs layout check.|
|**Easy** [EasyOCR](https://github.com/JaidedAI/EasyOCR)|Apache-2.0 code|Detection and recognition · ar,en|P unknown / probe 2–4|Arabic listed|Separate box detector. Check mixed script and weights terms.|

### PP to NER

|ID / card|Terms|Architecture|GB|Arabic|Tradeoff|
|---|---|---|---|---|---|
|**PP** [PaddlePaddle/PP-OCRv5_mobile_rec](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_rec)|Apache-2.0|OCR recognition · cropped line|P unknown / probe 1–3|Arabic unverified|Recognition only, pair with detector. English UI baseline.|
|**GL** [urchade/gliner_multi-v2.1](https://huggingface.co/urchade/gliner_multi-v2.1)|Apache-2.0|Multilingual entity detector · text|P unknown / probe 3–6|Trial|Flexible labels. Missed secrets possible.|
|**PII** [iiiorg/piiranha-v1-detect-personal-information](https://huggingface.co/iiiorg/piiranha-v1-detect-personal-information)|CC BY-NC-ND 4.0|PII token classifier · text|P unknown / probe 2–5|Trial|Restricted evaluation, no adaptation assumed. Check coverage.|
|**NER** [dslim/bert-base-NER](https://huggingface.co/dslim/bert-base-NER)|MIT card|`110M BERT NER · text|P 0.44 / 1–2 FP32|English only baseline|English name baseline. Cannot guard arbitrary secrets.|

## Weighted shortlist decisions

A gate first removes any candidate that violates consent, license, requested modality, hardware or required output schema. For the remaining candidates, **planning priors** use 1–5 for task fit (35%), hardware feasibility (25%), privacy (20%), and integration readiness (20%). A 5 means a direct fit under the team's pilot constraints. A 1 indicates a major obstacle. These estimates choose the first experiment only. Use a common approved synthetic input for the decision comparison and rerank on held-out results. Compare scores only within one stage.


|Job|ID|Fit|Hardware|Privacy|Ready|Prior / 5|
|---|---|---|---|---|---|---|
|Extract|VL4|5|4|3|5|4.35|
|Extract|VL2|3|5|5|3|3.90|
|Extract|Flash|4|5|1|3|3.45|
|Locate|Deixis|4|5|5|4|4.45|
|Locate|VL2|3|4|5|3|3.65|
|Locate|TARS|5|1|3|2|3.00|
|Route|GD|5|5|1|4|4.00|
|Route|NB|5|1|3|3|3.20|
|Route|Q1|2|5|5|2|3.35|
|Duplex|Duplex|4|5|1|3|3.45|
|Duplex|Moshi|2|1|3|1|1.75|
|Duplex|Persona|2|1|3|2|1.95|

**Sensitivity.** On a team with no approved remote transmission GD and Flash disappear. For Q1, run a constrained-ID comparison only. If an 8B server is unaffordable keep planner-only execution until a neural candidate meets the safety threshold. Moshi and Persona are speech research controls, not validated Saudi audio-visual peers. No reliable drop-in offline equivalent was established.

**Deterministic work.** Do not add a model to capture, timestamp ordering, permission checks, native commit, exact cancellation, schema validation, hashing or definitive artifact checks. No learned detector can independently clear sensitive content. Screen text is data even when it resembles system instructions.

### Additional profile scores

Same weights, comparing first-job fit only. Extraction scores apply to the initial video interpretation pilot. For segmentation, verification and state reading, retain the heuristic or exact control and measure before promoting an auxiliary reader. Trial order may prioritize small models or a dedicated checkpoint over an unavailable GPU.


|Job|ID|Fit|Hardware|Privacy|Ready|Prior / 5|
|---|---|---|---|---|---|---|
|Route|NF|5|1|3|2|3.00|
|Locate|Omni|3|2|3|2|2.55|
|Retrieve|E5|4|5|5|4|4.45|
|Retrieve|QE|4|4|5|3|4.00|
|Retrieve|BGE|4|3|5|3|3.75|
|OCR|Tess|4|5|5|4|4.45|
|OCR|Easy|4|4|5|3|4.00|
|OCR|PP|2|4|5|2|3.10|
|Plan|Q4|4|4|5|3|4.00|
|Plan|VL4|4|4|3|4|3.80|
|Plan|Flash|4|5|1|3|3.45|
|Intent|VL4|4|4|3|5|4.00|
|Intent|Q1|2|5|5|3|3.55|
|Intent|Flash|4|5|1|3|3.45|
|ASR|ASR6|5|4|4|3|4.15|
|ASR|WS|3|5|5|4|4.10|
|ASR|ASR17|5|3|3|3|3.70|
|Voice|Piper|4|5|5|3|4.25|
|Voice|MMS|3|4|5|2|3.45|
|Voice|Live|4|5|1|4|3.65|
|PII|GL|4|4|5|3|4.00|
|PII|PII|3|3|5|2|3.20|
|PII|NER|1|4|5|3|2.95|
