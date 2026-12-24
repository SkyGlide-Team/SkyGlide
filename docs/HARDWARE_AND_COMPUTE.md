# Sizing the pilot

[Per-model reservations](MODEL_SELECTION.md) · [Existing hardware evidence](MODELS.md) · [GPU placement](diagrams/rendered/17-compute-placement.svg)

**Observed developer machine** · Windows reports 16,861,405,184 bytes of physical memory (15.70 GiB) and Intel Iris Xe graphics. The inventory does not establish dedicated CUDA capacity. No Mac inventory or paid GPU reservation was available. Use synthetic examples for remote trials. Recheck prices before spending.

| Profile | Concurrent budget and placement | When to use it |
|---|---|---|
| CPU-only | Reserve 8 GiB for OS and Chrome, 2 GiB for app, 0.5 GiB media, 1 GiB CPU retrieval. About 4.2 GiB unallocated. | A/C tests, fixtures, approval and speech-free demo. No real-time VLM promise. |
| Small local | Same 10.5 GiB base plus a single 3 GiB trial model leaves around 2.2 GiB. Unload before a heavier trial. On 8 GB Macs keep only the host and a small test app. | Grounding first. Use 24–32 GB unified memory for larger Mac trials, count GPU memory once. |
| Hybrid | Local native control, opt-in conversational API and one NF4 job on a 16 GB-class T4. No dedicated GPU needed on the laptop. | Recommended for consented lab trials. Queue teaching jobs behind interaction. |
| Dedicated | Start with 32 GB server RAM and 24 GB Ampere+ VRAM for BF16 decision trials. A 17 GB weight allocation leaves nominal 7 GB for everything else. Split teaching onto a different worker or load serially. | Only after a bottleneck is measured. NVFP4 native trial requires Blackwell. |

All allocations except the device inventory and cited observations are estimates. Stop if sustained paging distorts timing. Profile at batch 1 before concurrency.

## Memory arithmetic

- **Weights.** Parameter count × bytes is a lower bound. A 4B NF4 lower bound is 2 GB. A Transformers load may download full precision shards first. Reserve 30 GB of scratch space for one VLM experiment and retain one revision at a time.
- **Qwen3-VL-4B KV.** With [36 layers, eight KV heads and 128 dimensions](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct/raw/main/config.json), two FP16 caches use `2 × 36 × 8 × 128 × 2 = 147456` bytes per token per sequence. At 8,192 total text and image tokens this is 1.125 GiB. Four independent sequences can consume 4.5 GiB before allocator overhead. Quantized weights do not imply quantized KV.
- **Vision.** Distinguish vision weights already counted from temporary activations. Twelve resized 448² RGB FP16 frames occupy 13.8 MiB as input tensors alone. Start with 2 GiB for workspace, 2 GiB runtime reserve and 1 GiB margin. A numerical floor of 1.86 GiB weights + 1.125 GiB KV + 5 GiB allowances is about 8 GiB. It excludes non-quantized modules and variable-resolution peaks. Measure peak before/after a vision prefill and compare with the same total token budget in text.
- **Buffer.** Width × height × 4 × 8 frames/s × 3 s = 84.4 MiB at 720p. A second staging copy doubles it. At 4 Mbit/s, 50 two-minute demos cost about 3 GB. A 60 KB 1 fps JPEG feed adds about 3.6 MB/minute before transport overhead. Mono 16 kHz signed 16-bit PCM adds 1.92 MB/minute one way.
- **Loading.** An 8 GB file at assumed 500 MB/s takes at least 16 s to read cold. Download at 100 Mbit/s takes at least 640 s. Initialization and compilation add latency. Keep one foreground model warm only while useful.
- **Throughput.** NB04's 70.51 s / clip implies about 0.85 clips/min at that workload. A hypothetical 40-token reply at 20 tokens/s takes 2 s after prefill. Record queue delay, first token, decode and verification separately. Never use that estimate as a decision latency result.

## Monthly cost worksheet

Planning scenario in USD at listed standard rates. Free tiers, taxes, region, storage, retries, context refresh and idle GPU time can change the invoice. These are alternative or optional lines. Select only the routes actually used.

| Billable quantity | Arithmetic | Estimate |
|---|---|---|
| [Duplex 1 audio and 1 fps video](https://aistudio.google.com/docs/models/gemini-live-duplex-1) | 300 active min × $0.105 | $31.50 |
| [Live 1 alternative](https://aistudio.google.com/docs/models/gemini-live-1) | 300 min each input voice and video × ($0.005 + $0.015) plus 100 min output voice × $0.018 | $7.80 before extra context |
| [Decision 2](https://aistudio.google.com/docs/models/gemini-decision-2) | 3,000 requests × 1,200 billed tokens including questions × $0.10 / 1M | $0.36 |
| [Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite) | 1M non-audio input × $0.25/M + 0.1M output × $1.50/M | $0.40 |
| [Example RTX 4090 listing](https://www.runpod.io/pricing) | 10 billed hours × $0.89, no storage | $8.90 |

Illustrative hybrid total with Duplex, decisions, Flash-Lite and rented compute is **$41.16**. At 80 verified tasks this is **$0.515 per verified task**. The rejected and failed cases still consume resources. Set an alert at $30 and request a decision before a proposed $50 pilot ceiling. No hardware or service has been purchased.

## Runtime selection

| Runtime | Where it helps | Constraint or explicit test |
|---|---|---|
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | CPU and Metal, [Deixis GGUF](https://huggingface.co/eschatialabs/Deixis-0.8B-GGUF) | Pin the matching vision projector. Check bounds on a fixed crop. |
| [Ollama](https://docs.ollama.com/windows) | LocalDive profile experiment on personal computers | Match the exact tag, inspect loaded size, never assume all GGUF vision backends align. |
| [MLX-VLM](https://github.com/Neywa-Labs/mlx-vlm) | Apple Silicon VLM comparison | Validate converted revision, image order and peak unified memory. No Windows path assumed. |
| [ONNX Runtime](https://onnxruntime.ai/docs/execution-providers/) | CPU Piper voice or exported classifier | Compare an English and Arabic sample against the original runtime. |
| [Transformers + bitsandbytes](https://huggingface.co/docs/transformers/main/en/quantization/bitsandbytes) | Existing T4 NF4 baseline | Pin the successful notebook stack in a separate worker. Do not use this as an Iris Xe sizing claim. |
| [vLLM](https://docs.vllm.ai/en/latest/getting_started/installation/gpu/) / [SGLang](https://docs.sglang.io/) | Supported Linux NVIDIA serving builds | Validate the exact [NVIDIA checkpoint](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4), GPU and System One endpoint with malformed and timed-out requests. An OpenAI-compatible chat route alone is insufficient. |

**Measurement plan.** Log CPU/RAM and GPU allocation once per second plus library peak counters per request. Warm up five times, collect at least 30 runs per size for exploration and 100+ before comparing tails. Sweep 4/8/12 frames, fixed resolution and identical examples. Report cold load separately. A no-key mock remains available if all workers are offline.
