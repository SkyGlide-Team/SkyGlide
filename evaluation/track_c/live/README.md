# Local Chrome and model evidence

[Results](results) · [Windows supervisor](../../../integration/track_c_review/WINDOWS.md) · [T4 instructions](T4.md) · [Research and sources](../../../docs/track_c/SHARED_BRAIN_DECISIONS.md)

## قرار التشغيل

القراءة البنيوية والتخطيط الرمزي هما المسار الافتراضي. أوصي بتجربة Qwen المحلي اختياريًا عند تعذّر التخطيط لأنه اجتاز إعادة الفحص والتنفيذ. يكفي Deixis عندما تقتصر الحاجة على اقتراح منطقة لعنصر، ولا يتطلب تشغيل النموذجين معًا. بقي GUI-Owl خارج المسار الافتراضي. هذه أمثلة تطوير صغيرة وليست تقديرًا للدقة على مهام مستقلة.

| النموذج المحلي | صحة موضع الزر أو غيابه | وسيط زمن العينة بالمللي ثانية | أعلى ذاكرة MLX بالـ MiB | تصدير CSV بعد نفاد ميزانية البحث | فقدان الربط وإعادة الفحص |
|---|---:|---:|---:|---|---|
| [Deixis 0.8B](https://huggingface.co/eschatialabs/Deixis-0.8B) | 4/4 | 419.4 | 2371 | لم يختبر | لم يختبر |
| [Qwen3-VL 4B 4bit](https://huggingface.co/mlx-community/Qwen3-VL-4B-Instruct-4bit) | 4/4 | 711.5 | 3565 | تحقق مستقل | تحقق مستقل |
| [GUI-Owl 1.5 4B Instruct](https://huggingface.co/mPLUG/GUI-Owl-1.5-4B-Instruct) | 3/4 | 1683.8 | 9026 | تحقق مستقل | توقّف عند خطأ إدراك |

قيس كل نموذج منفردًا على Mac مع MLX وChrome دون اتصال. تستعمل المقارنة أوزان Deixis وOwl الأصلية ونسخة Qwen المكممة، لذلك لا تعزل أثر حجم النموذج عن التكميم. يشمل الوسيط أول عينة ويستبعد تحميل النموذج. الذاكرة تخص MLX فقط. اختبرنا صيغة A لتحديد موضع Deixis ومحلل الإجابة المحلي، ولم نختبر خادم A على Windows. لا نتائج استدلال لـGUI-Actor قبل تشغيل الحزمة المنفصلة.

## What the measurements mean

- A real offline headless Chrome instance renders an authored report app outside the five canonical skills. The model sees pixels or a sanitized transition graph. Bounding boxes for scoring come from the harness. No hidden answer or expected coordinates enter the prompt. Two views have no target. Two have the same target in different positions. One run per model is a development check.
- In local_eval the two-state budget exhausts. Qwen and Owl generated an ordered route over approved development operators. The engine validated the chain, started one action and replanned. The baseline with its ordinary budget also downloaded the CSV. Exact filename and full Arabic contents were checked independently. The initial Qwen run without a response schema failed closed. Input correction while a separate model call was running took 0.078 ms for Qwen and 0.087 ms for Owl in these runs. These are single controller timings, excluding speech, device input and GPU drain. Both stale leases were rejected.
- In inspection_eval the app changes its selector and moves an active control. The first structural pass loses the binding, leaving a missing precondition. Ordinary search returns no_plan. The earlier mixed prompt failed closed. With an inspection-only request, Qwen saw two regions over time, requested a read of the CSV target and never received click authority. A fresh role, accessible name, modal, enabled state and hit test allowed a new structural observation and ordinary dispatch. The first and latest frames survived, six were coalesced and one result went stale. A host that already knows the fallback selector could also perform that re-read without inference. No proof of superiority over exhaustive structural rediscovery or of temporal causality is claimed.
- Continuous capture is A WindowStream. Its Windows source remains pending desktop acceptance. SemanticStream processes selected frames asynchronously. The Chrome development trials used sampled screenshots, including a burst. They did not run native streaming video inference. StreamingChatModel can parse incremental output separately. None of these measurements assumes continuous token output.
- One task owns one pipe. WindowChanges checks the grant, monotonic timestamps and heartbeat. Expired static evidence needs a fresh frame. Capture loss or revocation closes the gate. Restart only with a new authorized capture and reconciled task. At most one model call and one pending frame are retained by the pipe. The eight-entry tail holds bounded labels and coarse regions. Native acceptance uses ControlRegions with attested boxes and pixel contrast. It may abstain on different coordinate spaces. It never clicks. PointHints is the optional local inference adapter.
- The host can pass the same pipe to WindowChanges and Recovery. Install a per-task DecisionRouter through SkyGlideBrain's decision_router_factory with history.decision_context, explicit local consent and a reviewed finite vocabulary. Keep shadow mode until the release is reviewed. Inspection targets are advisory only. Use a fresh observation token and independent host reader. A denied or missing read leaves no plan. No Windows neural action release is implied.

## Reproduce

Use an isolated checkout with the A pin available, installed Chrome and Python 3.11 on Apple Silicon. From the checkout root run the following commands. The setup script is for fresh environments and downloads the three pinned public snapshots before switching to offline inference. Allow storage for all models. The reported runs used an existing MLX environment and separate review dependencies. The clean installer was syntax checked only.

~~~sh
bash evaluation/track_c/live/run_mac.sh "$PWD/logs/mlx-reproduction"
unzip -p logs/mlx-reproduction/Chrome-MLX.zip 'results/*-live.json'
git clone --filter=blob:none --sparse https://github.com/microsoft/GUI-Actor.git logs/gui-actor
git -C logs/gui-actor sparse-checkout set src
git -C logs/gui-actor checkout --detach 23f27214d5043bc79dce3523af030364aadc4a0e
python3.11 evaluation/track_c/live/make_actor_kit.py logs/gui-actor logs/mlx-reproduction/frames logs/SkyGlide-Actor.zip
python3.11 -m zipfile -e logs/SkyGlide-Actor.zip logs/actor-check
python3.11 logs/actor-check/actor_eval.py --check
~~~

The report app has no external resources. Only its four authored views belong in the Actor kit. Never substitute private screenshots. The builder uses the committed scorer, instructions and a minimal set of pinned upstream MIT files. No weights or secrets are bundled.
