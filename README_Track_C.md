# SkyGlide | Track C — Symbolic World Model & Adaptive Intelligence

## Track C integration review · 26 December 2026

Start with the [integration guide and team messages](integration/track_c_review/README.md), [integration tracker](docs/track_c/INTEGRATION_TRACKER.md) and [architecture and model decisions](docs/track_c/SHARED_BRAIN_DECISIONS.md). The isolated continuation branch is `track-c/shared-brain-next` from `2df9cb5`.

The v0.3 EventHost remains the control path. C now consumes A's approved window stream, cancels stale ranking, checks semantic parent evidence, supports typed ordered lists internally and links reviewed dynamic templates to matching wire profiles. The latest A Explorer port is exercised with D's offline checker and a simulated UI. D's live gate remains closed. The five B registry rows are still pending. [Windows acceptance](integration/track_c_review/WINDOWS.md) separates the Chrome fixture from A's standalone Explorer lab.

## Historical checkpoints

## Model quality recovery — 25 Dec 2026

- **No GUI model approved:** Qwen3-VL-4B 14/36 and UI-TARS-1.5-7B 5/36 on matched ScreenSpot-Pro; both 0/6 on Chrome artifact tasks. Corrected parsing alone does not solve this. [Recovery methodology and run commands](docs/track_c/GUI_AND_NEURAL_RECOVERY.md).
- **Neural Fast Decisions V2:** [Colab notebook](notebooks/Track_C_Neural_Fast_Decisions_V2.ipynb), actual router CPU baseline 15/15 stateful wire + 31/31 graph cases per lane, [raw CPU reports](evaluation/track_c/reports/neural_fast_v2_cpu.json). Actual providers/GPU pending; do not infer quality from fallback.
- **D local STOP:** reported Windows before/after Save checks passed through the EventHost with independent Chrome artifact verification. This is not yet full voice/video learning acceptance.
- **D independent evaluation:** five intent catalog IDs; file adapters pending. Recognition labels separate from real execution. [Dataset contract](docs/track_c/GUI_AND_NEURAL_RECOVERY.md#track-d-independent-dataset-handoff-no-schema-change).
- No changes to shared v0.3, A, B or D.

## Current integration checkpoint — 25 Dec 2026

- **A/C:** Track A reported native Windows Chrome correction success with EventHost C `bfd53d9` and A `6062472`; one corrected folder, zero original, one Save. This is fixture-based native acceptance, not B/D/model integration.
- **macOS:** Same C runner now supports A's native Mac AX backend using a fresh Chrome profile, exact process/window scope and independent persisted Bookmarks verification. [Run instructions](integration/ac_event_host/README.md#macos-native-ac-acceptance-new-runner-mode). Software suite: **153/153**; three mock scenarios passed. Native macOS execution is pending.
- **A/D:** Repeat local STOP before/after Save on native desktop, then connect D's actual trusted local control to the same EventHost. Do not retry an uncertain Save.
- **B:** Need reviewed real-video skill, evidence, and runtime capability mapping for Learn-by-Watching acceptance.
- **Model selection:** Keep the model independent of the shared brain. GUI grounding and neural decision comparisons must use actual completed inference evidence; no winner frozen from incomplete results.


## Track C development branch — Event-driven Brain (24 Dec 2026)

This branch is an opt-in C-only extension, not a new integration contract. See [Event-driven Brain — implementation, interfaces and evidence](docs/track_c/EVENT_DRIVEN_BRAIN.md). Existing A/B/D handoffs remain unchanged. The frozen baseline is `6c54f2c4320e87862792821fa24d9ede55d41e8a`. The event host and bounded metadata history passed 8 new software tests; the local suite corresponding to the base files plus this change passed 141 tests. No real desktop/model benchmark was performed here. Neural routing and streaming inference remain subsequent work.

> **Team integration entry point** • آخر تحديث: 24 ديسمبر 2026
>
> هذا هو المرجع الحالي للتكامل مع Track C. اقرئي القسم الخاص بمسارك أولًا.
> العقد المشترك المعتمد حاليًا هو **v0.3**؛ توسعته مقترح قيد الاتفاق، لا تغيير مفروض على الفريق.

[Track A — Computer Use](#track-a) · [Track B — Skill Learning](#track-b) · [Track D — Intent & Privacy](#track-d) · [Shared Brain](#shared-brain) · [Integration](#integration) · [Status & Evaluation](#status)

**متابعة التسليمات:** [Integration Tracker (A/B/D/C)](docs/track_c/INTEGRATION_TRACKER.md) — ما وصل، ما ننتظره، ومعايير استلام كل تراك. يشمل واجهة Interrupt Handler الحالية.

### تحديث C — Dynamic Skill Integration (24 ديسمبر)

تم تنفيذ المسار الداخلي للمهارات الجديدة دون تغيير v0.3 أو أكواد A/B/D.

| المكون | أين الكود؟ | ما الذي يحتاجه من الفريق؟ |
|---|---|---|
| Dynamic Skill Adapter | [dynamic_skill_adapter.py](intelligence/dynamic_skill_adapter.py) | B: مخرجات research-04.1 الفعلية + بصمات الأدلة؛ A: القدرات والحقائق القابلة للتحقق؛ مراجعة مستقلة لآثار الخطوات والهدف |
| Dynamic Skill Binding | [dynamic_binding.py](intelligence/dynamic_binding.py) | D: نية موثوقة ومعاملات opaque مع تحقق الصلاحية والنوع؛ A: سلطة القدرات الحالية |
| Shared Brain | [brain.py](intelligence/brain.py)، [adaptive.py](intelligence/adaptive.py) | جلسة A/D الفعلية؛ المكونات الجديدة تستخدم نفس Symbolic Planner والتحقق وبوابة التنفيذ الحالية |

الـ Adapter يقبل مهارة لا توجد في كتالوج v0.3، ويرفض الخطوات التي لا تدعمها القدرات أو لا يمكن إثبات أثرها. المهارة تبقى candidate حتى مراجعة digest دقيق. بعد الاسترجاع، يربط C المعاملات في الذاكرة فقط، يختار خطواتها حسب الحقائق المرصودة، ويعيد فحص الإصدار والقدرات والمدخلات قبل بدء التنفيذ. لا يكتب المعاملات الخاصة بالمهمة في سجل المهارات.

**المتاح الآن:** C-side internal API و20 اختبارًا جديدًا (133 إجمالًا). **ليس متاحًا بعد:** public dynamic wire، استخراج تلقائي كامل للآثار من فيديو B، أو تشغيل حقيقي على Windows؛ عمليات B مثل select تحتاج primitive موثوقًا من A ولا نحولها إلى نقرة تخمينية. مطابقة المرادفات الحالية exact bilingual، وليست إثباتًا لفهم اللهجة. التفاصيل في [Dynamic Skills RFC](docs/track_c/DYNAMIC_SKILLS_RFC.md#c-internal-dynamic-integration).

## 1. ما الذي نبنيه؟

SkyGlide يتعلم مهارة من فيديو المستخدم، يفهم هدفه بالعربية أو بالإنجليزية، ثم يختار خطوات التنفيذ وفق الحالة الحقيقية للتطبيق. إذا تغير الهدف أو الواجهة أثناء العمل، يعيد التخطيط بدل إعادة تشغيل تسجيل أو تنفيذ قائمة ثابتة. المعرفة المكتسبة تخضع للمراجعة قبل إعادة استخدامها.

**مساهمة C:** تمثيل الحالة والمعرفة رمزيًا، تخطيط اعتمادًا على شروط وإجراءات وآثار متوقعة، إدارة تغير النية، التحقق من النتيجة الفعلية، وتحديث المعرفة من الأدلة. هذا ليس نموذج Foundation Model جديدًا، ولا بديلًا عن نماذج Qwen أو محركات التحكم.

<a id="shared-brain"></a>
## 2. Shared Brain — كيف ترتبط التراكات؟

الـ Brain هو نقطة تنسيق مسار C داخل التطبيق، وليس LLM مستقلًا ولا قاعدة بيانات تجمع الشاشة والصوت الخام. **متاح ككود**؛ تشغيله كجزء من التطبيق النهائي يتطلب ربطه مع A وB وD.

```mermaid
flowchart TD
    D["D: Arabic / English / Saudi dialect, intent, consent"] -->|"IntentUpdate + input onset / approval"| C
    B["B: Learn by Watching"] -->|"Reviewed versioned Skill + evidence"| C
    A["A: Desktop runtime and live stream"] -->|"Sanitized Observation + ActionResult"| C
    subgraph C["C: Shared Brain"]
        W["Symbolic World State"] --> P["Adaptive Planner"]
        K["Reviewed symbolic knowledge (SQLite)"] --> P
        I["Intent revisions / execution gate"] --> P
        P --> V["Verification and experience feedback"]
        V -->|"Reviewed knowledge only"| K
    end
    C -->|"One Action proposal, task state / stop"| A
    C -->|"TaskState / clarification / approval request"| D
```

**دورة العمل:** A يراقب، B يعرّف المهارة، D يحدد النية والصلاحية، C يقرر الخطوة التالية. A ينفذ بعد التحقق المستقل ويرجع نتيجة وملاحظة حديثة؛ C يتحقق ثم يخطط من جديد. إشارة بدء كلام/كتابة المستخدم من D تبطل الخطط المعلقة قبل انتهاء ASR أو inference. الأثر الذي حدث فعلًا لا يُلغى تلقائيًا.

| داخل Brain | المسؤولية | ملف الكود |
|---|---|---|
| `SkyGlideBrain` | نقطة تجميع واحدة لكل تطبيق محلي، وسجل معرفة مشترك مع فصل النوافذ والمهام | [brain.py](intelligence/brain.py) |
| `TaskBrain` / `AdaptiveEngine` | جلسة لكل مهمة، intent/plan revisions، إبطال الإجراءات القديمة، إدارة إجراء واحد قيد التنفيذ | [brain.py](intelligence/brain.py)، [adaptive.py](intelligence/adaptive.py) |
| Symbolic World State | الحقائق المؤيدة بملاحظة حالية؛ المجهول ليس صحيحًا ولا خطأً | [world_state.py](intelligence/world_state.py)، [models.py](intelligence/models.py) |
| Adaptive Planner | بحث محدود الكلفة عبر الانتقالات المعتمدة؛ لا ينفذ النقرة بنفسه | [planner.py](intelligence/planner.py) |
| Dynamic Skill Registry | حفظ تعريفات مهارات جديدة بإصدارات immutable ومراجعة مرتبطة بـ digest؛ discovery للمصرح بها حسب التطبيق والنطاق والقدرات | [dynamic_registry.py](intelligence/dynamic_registry.py) |
| Knowledge & Learning | SQLite محلي، مرشحات معرفة، مراجعة الإصدارات، تعليق القواعد عند تناقض الأدلة | [knowledge_store.py](intelligence/knowledge_store.py)، [experience.py](intelligence/experience.py) |
| Verification | إثبات الأثر من حالة لاحقة مرصودة بدل الاكتفاء بتوقع المخطط | [verification.py](intelligence/verification.py) |
| Team bridge | التحقق من رسائل v0.3، ربط المهارة، الواجهات الموجهة من التطبيق | [wire_v03.py](intelligence/wire_v03.py)، [wire_session.py](intelligence/wire_session.py)، [runtime_driver.py](intelligence/runtime_driver.py) |

**الفرق بين حالة العمل والمعرفة:** الحالة مؤقتة خاصة بالمهمة الحالية؛ المعرفة وصف قابل لإعادة الاستخدام للمهارات وشروطها وآثارها. التخطيط لا يجعل توقعات النموذج حقائق فعلية. التعلم هنا رمزي ومراجع وليس تحديثًا تلقائيًا لأوزان Qwen.

لا ننشئ Brain مستقلًا داخل كل مسار أو scheduler إضافيًا. A يحتفظ بمحرك التنفيذ والعرض، B باستخلاص المهارة ومكتبتها، D بفهم المستخدم والخصوصية والموافقات. C لا يمنح صلاحيات ولا يلتقط الشاشة أو يحول الصوت بنفسه.

## 3. Quick reference — تبادل البيانات

الجدول يفرق بين رسالة JSON معرفة بالفعل في v0.3 ونداء داخلي مقترح للتكامل. ليس مطلوبًا من بقية المسارات إعادة كتابة أكوادها بناءً على أسماء الدوال الداخلية.

| Interface | الاتجاه | الوظيفة | شكل التكامل الحالي |
|---|---|---|---|
| `Observation` | A → C | حالة الواجهة والعناصر والحقائق المرصودة بعد التنقية | JSON v0.3 + إثبات موثوق لحداثة الملاحظة |
| `Action` | C → A | الإجراء التالي فقط، مع معرف الهدف والإصدارات والصلاحية الزمنية | JSON v0.3؛ اقتراح لا إذن تنفيذ |
| `ActionResult` + fresh `Observation` | A → C | نتيجة الإجراء والحالة الفعلية بعده | JSON v0.3 لكل رسالة |
| `Skill` | B → C | مهارة بإصدار وخطوات وشروط وآثار وأدلة | JSON v0.3 حاليًا؛ الأوسع قيد الاتفاق |
| Skill registration / review status | C → B | نتيجة قبول المعرفة أو الحاجة لمراجعتها | API داخلي؛ ليست رسالة v0.3 جديدة |
| `IntentUpdate` | D → C | نية جديدة، تعديل أو إلغاء، ومعاملات كـ slot references | JSON v0.3 |
| `ApprovalDecision` | D → C (ثم A عند البدء) | قبول أو رفض الإجراء المحدد | JSON v0.3 + مصادقة حقيقية |
| `TaskState` / clarification | C → D / UI | حالة المهمة، التقدم، المراجعات، الإجراء المعلق | TaskState v0.3؛ السؤال/التفاصيل عبر API التطبيق |
| Input onset / stop | D → C، C → A | إغلاق بوابة الإجراءات التالية فور بدء مدخل أو إيقاف، وطلب مقاطعة الإجراء الجاري بهويته | `driver.begin_input()` / `driver.stop()` + A `request_cancel(identity)`؛ ليس JSON جديدًا |
| Sanitization / policy / slot authority | D + A → C/A | تنقية البيانات، التحقق من التطبيق والموافقة وملكية المرجع | خدمة موثوقة في التطبيق؛ لا يكفي flag في JSON |

> لا ترسلي بيانات شاشة خام أو بيانات حساسة إلى المستودع. لا تسجلي قيم الموظفين أو مراجع slots الخاصة بالمهمة في الذاكرة الدائمة. مشاركة الملفات الرسمية عبر مستودع الفريق، والبيانات الفعلية داخل البيئة المصرح بها.

<a id="track-a"></a>
## 4. Track A — Computer Use & Runtime

**ابدئي الآن؛ لا تحتاجين انتظار الانتهاء من C.** المطلوب أول Runtime فعلي قابل للربط، وليس استبدال LocalDive/OpenSky أو نسخ محرك آخر.

| Interface | الاتجاه | المطلوب عمليًا |
|---|---|---|
| `Observation` | A → C | من إطار حديث في البث المستمر (مع بيانات UI/AX عند توفرها)، `observation_id`، `window_id`، `elements`، `facts`، `timestamp`؛ اربطي الحقائق بالدليل المرصود. |
| `Action` | C → A | استقبلي Action واحدًا، أعيدي تحديد الهدف الدلالي والتحقق من النافذة/الصلاحيات/الموافقة في لحظة بدء التنفيذ. |
| `ActionResult` + `Observation` | A → C | نفس `action_id` و`intent_revision` و`plan_revision` الأصليين؛ أرسلي ملاحظة مستقلة حديثة حتى عند الفشل أو نهاية إجراء قديم. |
| Stop | C/D ↔ A | لا يبدأ إجراء قديم بعد إغلاق البوابة؛ أوقفي الجاري إن كان قابلًا للإلغاء، ثم أبلغي بأثره الحقيقي. |

**من C:** [RuntimePort](intelligence/runtime_driver.py) يحدد `capture()`، `authorize_and_start(action, approval)`، `poll_result()`. [WireSession](intelligence/wire_session.py) ينسق `capture_token()` / `observe()` / `propose()` / `dispatch()` / `settle()`.

- لا تغيري Streaming إلى screenshots منفصلة بسبب اسم `screenshot_ref` في v0.3: المرجع يبقى دليل إطار من النافذة المسموح بها، ومالك البث هو A.
- قبل إجراء حفظ، وفري الحقائق الحالية عن نوع الـ dialog **وكل القيم المطلوب اعتمادها**؛ لا ترسلي فقط آخر حقل تمت كتابته.
- ترتيب الهدف لا يعتمد على إحداثيات ثابتة. يجب إعادة تحديد العنصر المفعّل والفريد في النافذة الحالية؛ الدعم العام خارج عناصر v0.3 يحتاج التوسعة المشتركة.
- `authorize_and_start` يجب أن يبدأ الإجراء المصرح المحدد فورًا؛ لا يضعه في طابور مستقل. False يعني لم يبدأ أي أثر. لا تعيدي المحاولة آليًا إذا كانت النتيجة مجهولة.
- `RuntimeDriver.tick()` يديره worker واحد، وليس UI thread أثناء inference أو عدة schedulers متنافسة.

**تحديث الإيقاف:** A يوفر `request_cancel(identity) -> bool` غير حاجب، scoped للإجراء نفسه؛ True يعني استلام الطلب، وليس إثبات الإلغاء. بعده `poll_result()` مع ملاحظة فعلية؛ أثناء انتظارها تظهر الحالة Stopping / reconciling. [التفاصيل](docs/track_c/INTEGRATION_TRACKER.md#new-interruption-handoff--c-side-compatible-with-v03).

**أول تسليم إلى C:** رابط branch/commit + طريقة تشغيل A على macOS/Windows + adapter entry point + مثال حقيقي من نافذة Chrome مع بيانات غير حساسة + ActionResult وملاحظة بعده + آلية الإيقاف. نبدأ على أول نظام متاح ثم نعيد التشغيل على الآخر.

<a id="track-b"></a>
## 5. Track B — Learning from Demonstrations & Skills

**أكملي استخراج الفيديو الآن، ولا تنتظري C أو A.** C لا يعيد استخراج الفيديو ولا يملك واجهة تسجيل B.

| Interface | الاتجاه | المطلوب عمليًا |
|---|---|---|
| Reviewable `Skill` | B → C | معرف وإصدار، التطبيق، معاملات متغيرة، خطوات وشروط وآثار مرصودة، ودليل زمني من العرض. |
| Skill review/evidence | B + المراجع المصرح → C | مراجعة مستقلة لمحتوى المهارة ونسختها؛ لا يكفي `review_status: reviewed` من النموذج. |
| Registration result | C → B | `brain.dynamic_skills.register(...)` لتعريف داخلي مرشح؛ مراجعة الإصدار عبر `decide`. ليس بديلًا عن JSON v0.3 أو إذنًا للتنفيذ. |
| Execution feedback | C → B / UI | نتيجة التحقق والتناقضات لمراجعة إصدار المهارة؛ ليست تحديثًا صامتًا لخطوات B. |

**من C:** [SkillProfile.register](intelligence/wire_v03.py) لدعم مهارات v0.3، و[`compile_skill`](intelligence/skill_adapter.py) و[DynamicSkillRegistry](intelligence/dynamic_registry.py) للتمثيل الداخلي الأكثر عمومية. السجل الجديد ليس صيغة wire متفقًا عليها، ولا يفعّل المهارة تلقائيًا.

- حزمة B Integration Kit v0.4 ما زالت تستخدم **عقد الفريق v0.3**، الذي يحدد مهارات وخطوات مسبقًا. هذا لا يكفي لإثبات استخراج مهارة غير معروفة من فيديو.
- لا نريد تحويل الفيديو إلى اختيار خطة من `PLANS[skill_id]` فقط؛ نحتاج مخرجات فعلية تميز الهدف، المعاملات، الخطوات الضرورية، الشروط، الآثار والأدلة. عند الغموض تُراجع المهارة بدل اختراع معلومات.
- ليس المطلوب تغيير العقد منفردة؛ راجعي [مقترح Dynamic Skills](docs/track_c/DYNAMIC_SKILLS_RFC.md) واتفقوا على schema موحد مع A/D/C.
- أرسلي مهارة جديدة مستخلصة من فيديو حقيقي بمثال غير موجود مسبقًا في الكتالوج + فيديو/لقطات مسموح بها محليًا، وصف الإصدار، الدليل، ومثال تطبيق على حالة مختلفة. لا ترسلي ملفات خاصة على GitHub.
- يجب أن يبقى تعلم المهارة بالمشاهدة هو المصدر الأساسي؛ أحداث الماوس أو تعليق المستخدم مساعدة اختيارية ومعلنة، وليست خطة مكتوبة يدويًا تحسب نجاحًا للتعلم.

**أول تسليم إلى C:** ملف Skill JSON الفعلي (مع `candidate/reviewed` والأدلة) + اسم دالة الاستدعاء من B + طريقة مراجعة النسخة + حالة تعميم على واجهة أو مدخل جديد. إذا لم تمرر المهارة الجديدة v0.3، شاركيها كمرشح منفصل حتى يوافق الفريق على التوسعة، دون كسر النسخة الحالية.

<a id="track-d"></a>
## 6. Track D — Multimodal Intent, Arabic, Privacy & Permissions

**أكملي فهم النية باللهجة السعودية والصوت/النص والمراجع المرئية والخصوصية الآن.** لا تنتظري انتهاء B. D يربط كلام المستخدم بهدف واضح؛ C يخطط له ولا يحتاج حفظ الصوت الخام.

| Interface | الاتجاه | المطلوب عمليًا |
|---|---|---|
| Input onset | D → C | `epoch = session.begin_input()` فور بدء الكلام/الكتابة وقبل inference؛ احتفظي بالـ epoch مع الطلب. |
| `IntentUpdate` | D → C | رسالة تحتوي المعرفات والإصدار والنوع واللغة والمهارة والمعاملات والمراجع؛ modify يحمل المعاملات الجديدة كاملة، cancel بلا slots. |
| `TaskState` | C → D | حالة المهمة وإصداراتها والإجراء المعلق لتحديث الواجهة وإدارة التصحيح. |
| `ApprovalDecision` | D → C/A | موافقة موثقة على الإجراء بعينه؛ لا تعيدي استخدام موافقة قديمة. |
| Slot / privacy authority | D + A → C/A | تحقق من ملكية المرجع opaque داخل المهمة، صلاحية استخدامه، التنقية، وأن القيم لا تُخزن دون إذن. |

**من C:** [CatalogSession](intelligence/catalog_session.py)، [WireSession](intelligence/wire_session.py)، [goal_grounding.py](intelligence/goal_grounding.py) و[local_model.py](intelligence/local_model.py) مسار اختياري لاستدعاء مودل محلي مضبوط؛ لا نكرر ASR أو فهم اللغة الخاص بـ D.

- الملف الذي استلمناه `intent_catalog.json` (catalog v1.0 / schema 0.3) يحوي 20 intent و`live_execution: false`. ثلاثة browser adapters للتجارب فقط، والباقي pending/blocked. لا تفعلي هذا الخيار قبل تحقق الصلاحيات والتنقية.
- دعم المهارات المكتسبة بعد التشغيل يتطلب استرجاعًا من سجل مهارات مراجع، بدل قائمة intent IDs ثابتة للأبد. مقترح العقد في [RFC](docs/track_c/DYNAMIC_SKILLS_RFC.md).
- في أمر «سوها نفس طريقتي، لا خلها باسم ثاني»، D يفهم النية/التصحيح ويصدر تحديثًا؛ C يبطل الخطة والإذن القديمين ويتحقق من واقع الشاشة قبل التنفيذ.
- الإلغاء أثناء الإجراء لا يمحو أثر إجراء بدأ قبل الإلغاء؛ A يبلّغ بنتيجته وD يعرض الوضع الحقيقي.
- C لا يمنح صلاحية استخدام البيانات أو التنفيذ. يلزم مصادقة من التطبيق، وسياسة مستقلة، وتأكيد المستخدم عند الحاجة. حتى loopback لا يثبت عدم التخزين/telemetry.

**تحديث المقاطعة:** D/UI يستدعي `epoch=driver.begin_input()` قبل inference، ثم `driver.submit_intent(payload,input_epoch=epoch)`. الإيقاف الصريح من UI يذهب مباشرة إلى `driver.stop()`. لا نضيف pause/resume إلى wire v0.3 منفردًا. إصلاح تصنيف الإلغاء باللغة العربية ما زال مطلوبًا من D.

**أول تسليم إلى C:** رابط branch + طريقة استدعاء D + رسالة IntentUpdate جديدة ثم modify/cancel من inference فعلي (بقيم غير حساسة) + خدمة slot/approval authority ونداء input onset. قيّمي فهم العربية واللهجة وcode-switching، لا مجرد صحة JSON.

<a id="integration"></a>
## 7. Integration — ترتيب الربط بدون تعطيل التراكات

### A / B / D: أرسلي أول مخرج قابل للاستخدام فورًا

1. تثبيت العقد المشترك ومصدره وإصداره (لا نعتمد نسخ fixtures كمرجع الإنتاج).
2. A يربط Runtime أولي على نافذة اختبار فعلية مع صلاحيات واضحة؛ B يرسل أول Skill مستخرج من فيديو؛ D يرسل أول IntentUpdate + input/approval hooks.
3. C يركّب `SkyGlideBrain → TaskBrain → WireSession → RuntimeDriver` ويوفر الاستدعاءات للمسارات. نستخدم sandbox مصرحًا ومفصولًا للاختبار؛ ملف D الحالي لا يسمح بتشغيل إنتاجي.
4. اختبار مهارة على تطبيق حقيقي ثم تغيير المدخل في منتصف التنفيذ. نوثق الـ trace والنتيجة المستقلة عن المخطط.
5. بعد موافقة الفريق على التوسعة، نضيف دعم المهارة الجديدة غير المعروفة سابقًا؛ نكرر من فيديو إلى تنفيذ على حالة/واجهة مختلفة.
6. نقيّم النظام مقابل نفس المودل والمحرك والميزانية من دون المعرفة الرمزية، ثم ننشر المنتج بعد تحقق الأمان والتثبيت على الأنظمة المستهدفة.

تركيب فعلي يتطلب `trusted_observation`، `slot_authority`، `evidence_slot_authority`، `approval_authority` ومراجعة المهارة. لا تستخدموا callbacks تعيد True دائمًا خارج اختبارات البرمجيات.

**أين نطور؟** كل تراك يحتفظ بفرعه؛ C على `track-c/intelligence`. لا تعديل على main أو ملفات بقية المسارات إلا باتفاق وPR. استخدموا VS Code/بيئة Python المحلية للتكامل مع desktop، وColab T4 للاستدلال أو التدريب على بيانات اختبار غير حساسة؛ Colab لا يتحكم بسطح مكتب الماك.

### Dynamic Skills — interface داخل Brain (متاح الآن)

من داخل C، `brain.dynamic_skills` هو سجل تعريفات مستقل عن executor. يمكن تسجيل تعريف داخلي `SkillTemplate` بعد تحقق سياسة التخزين، ومراجعة exact digest عبر `decide`، واسترجاع metadata عبر `available(scope_id, application, capability_authority=...)`. النسخة الجديدة غير المعتمدة لا تستبدل النسخة المعتمدة، وإيقاف أحدث نسخة لا يعيد تنشيط نسخة أقدم. المراجع والقدرات والتخزين تحتاج سلطات التطبيق الفعلية، ولا تكفي flags من المودل. [التفاصيل](docs/track_c/DYNAMIC_SKILLS_RFC.md#internal-registry-implementation).

لا تحولوا التنسيق الداخلي إلى wire جديد، ولا تستخدموا السجل كسماح للتنفيذ: حتى المهارة المراجعة لا تتحول تلقائيًا إلى مشغلات معتمدة في planner، ولا يتجاوز التسجيل v0.3 أو سياسة D. نربط العملية بعد اتفاق الفريق.

### تشغيل اختبارات مسار C

من جذر فرع C، Python 3.11+:

```bash
python -m pip install 'pydantic>=2,<3' 'jsonschema>=4,<5'
python -m unittest discover -s tests/track_c -q
python -m evaluation.track_c.eval_wire_scenarios --repetitions 10 --output wire_eval.json
```

**تقييم مساهمة C (الأولوية):** [Track_C_Qwen_Brain_T4.ipynb](notebooks/Track_C_Qwen_Brain_T4.ipynb). يشغّل أوزان Qwen الحقيقية على T4، ويقارن Qwen reactive مع Qwen + Brain (نفس النموذج، الأوامر، الحقائق والقواعد المعروضة وبيئة التنفيذ). 4 حالات مزدوجة للبدء، ثم 28 حالة مزدوجة للتقييم الكامل؛ مثال على بداية مختلفة وتصحيح وإلغاء. يسجل نجاح artifact مستقل، عدد استدعاءات المودل، token counts، زمن التنفيذ والإجراءات. `eval_qwen_brain.py` يستخدم WireSession الفعلي في C؛ الـ baseline يختار العملية التالية عبر Qwen، مع بوابة مشتركة لمنع الحفظ الخاطئ. هذه مقارنة للتخطيط الرمزي مقابل الاختيار المتكرر، لا تثبت تعلم الفيديو أو desktop أو التفوق على SkyDive. **Pilot v1 الحقيقي (Tesla T4، NF4، 23 ديسمبر):** 8/8 تشغيلات مكتملة، 0/4 نجاح لكل مسار؛ 0/4 intent exact لكل مسار، ولا إجراءات منفذة. كل الحالات توقفت قبل التخطيط بسبب تصنيف event غير صحيح أو قيم نصية بدل slot IDs أو حقول إضافية. لم تُقَس فائدة Brain من هذه النتيجة. في v2 أصلحنا طبقة تقييم مشتركة: استخراج القيم الحرفية ثم ربطها بمعرفات typed slots مطابقة تمامًا في vault اصطناعي؛ مع رفض النوع أو الحقول أو القيم غير الصحيحة. لا تعديل على عقد الفريق أو صلاحيات D. أُعيد نفس pilot باسم جديد؛ لا ندمج النتائج مع v1. متوسط استدلال v1: 1822.064ms reactive و1634.756ms symbolic؛ لا يدل على تسريع التخطيط لأن التخطيط لم يبدأ.

**Pilot v2 الحقيقي (Tesla T4، NF4، 23 ديسمبر):** [التقرير](evaluation/track_c/reports/qwen_brain_pilot_v2.json)، [v1 للمراجعة](evaluation/track_c/reports/qwen_brain_pilot_v1.json). تحققنا من تطابق fingerprint مع كود evaluator وأعدنا حساب summary. 8/8 تشغيلات، 3/4 نجاح لكل مسار؛ 4/4 initial intent لكل مسار. ضمن الحالات الثلاث المشتركة الناجحة: model calls 13 → 4 (−69.2%)، output tokens 131 → 69 (−47.3%)، elapsed 13.764s → 6.225s (−54.8%)، actions 8 → 8. نجح تعديل الاسم أثناء التنفيذ في المسارين؛ بوابة C رفضت الإجراء القديم بعد التعديل. فشل الإلغاء العربي في المسارين لأن Qwen صنّفه modify، ولم يحدث حفظ أو إجراء لاحق؛ هذا ليس نجاح إلغاء. لا نستنتج تفوقًا في نجاح المهام، أو مقارنة مع SkyDive، أو نتائج فيديو/سطح المكتب من pilot. الخطوة التالية full v2 (56 تشغيلًا، يتضمن pilot؛ ليس holdout مستقلًا) دون تغيير prompt أو evaluator، ثم تقييم مستقل لإصلاح الإلغاء مع D.

**Full v2 – resume hotfix (23 ديسمبر):** توقف التشغيل الحقيقي عند `00-revise_bookmark/qwen_symbolic` لأن Qwen أعاد نفس المعاملات في modify؛ C رفض عبر ValueError قبل بدء الحفظ. حوّلنا رفضَي unchanged modification / abandoned handle cannot be reused إلى CatalogDecision invalid دون تغيير صلاحيات أو قواعد أو نموذج أو evaluator. مسار C يسجل `revision_rejected` وفشلًا بدل crash. حالة baseline التي حفظت الاسم القديم لا تُحذف ولا تُصلح. أُضيف اختبار regression للحالة، ونجح 113 اختبارًا محليًا. النوتبوك الحالي في GitHub يحوي نفس hotfix الضيق داخل snapshot؛ fingerprint الـ evaluator لم يتغير. لاستئناف نوتبوك v2 المفتوح سابقًا دون إعادة تحميل الأوزان أو حذف checkpoint، شغّل الخلية التالية ثم Full Evaluation:

```python
from evaluation.track_c.eval_qwen_brain import Harness
from intelligence.catalog_session import CatalogDecision
if not hasattr(Harness, "_original_intent"):
    Harness._original_intent = Harness.intent
def safe_intent(self, *args, **kwargs):
    try:
        return self._original_intent(*args, **kwargs)
    except ValueError as e:
        if str(e) in ("unchanged modification", "abandoned handle cannot be reused"):
            return CatalogDecision(status="invalid")
        raise
Harness.intent = safe_intent
```

الـ checkpoint الجزئي محفوظ؛ لا نغيّر أو نستبعد نتائج الحالات التي انتهت. هذا إصلاح في تسجيل نتيجة رفض معروف، وليس تحسين فهم النية أو إعادة تشغيل خفية. Full v2 اكتمل بعد الاستئناف؛ انظري النتيجة أدناه.

**Full v2 — 56/56 تشغيلًا فعليًا (23 ديسمبر):** [Raw report](evaluation/track_c/reports/qwen_brain_full_v2.json) · [تحليل مفصل + D handoff](docs/track_c/QWEN_BRAIN_FULL_V2.md). نجاح 18/28 (64.3%) مقابل 17/28 (60.7%)؛ 22/28 initial intent لكل ذراع؛ wrong commits 0 مقابل 2. في الحالات المشتركة الناجحة الـ17: calls 68→21 (−69.1%)، output tokens 673→354 (−47.4%)، elapsed 75.107→27.847 ثانية (−62.9%، 2.70×)، actions 40→40. من الـ18 حالة ذات النية والتحديثات الصحيحة في المسارين: 18/18 symbolic و17/18 reactive، نتيجة شرطية لا نسبة نجاح كاملة. 10 إخفاقات symbolic كلها من resolver النصي: 6 URL، 2 cancel، 2 modify. تدعم النتائج الكفاءة ضمن هذا النطاق، ولا تثبت تفوقًا عامًا أو دقة desktop/فيديو أو continual learning. ننتقل لتكامل A/B/D، ولا نضبط النموذج على حالات التقييم ثم نعرضها كحالات محجوبة.

للتقييم اللغوي المنفصل مع Qwen3-VL-4B افتحي [Track_C_Qwen_Catalog_T4.ipynb](notebooks/Track_C_Qwen_Catalog_T4.ipynb) في Colab T4. يغطي النص/اللهجة على كتالوج D، **لا** تقييم فيديو أو desktop أو أداء مساهمة C وحدها. هذا التشغيل لم ينفذ فعليًا في بيئة C حتى الآن. لا تُحمّلي محتوى مؤسسيًا إلى Colab.

<a id="status"></a>
## 8. Status & Evaluation — ما الذي يعمل وما الذي ينقص؟

**تحديث 24 ديسمبر — مراجعة فروع الفريق:** [Integration Tracker](docs/track_c/INTEGRATION_TRACKER.md#24-december--cross-track-review-and-next-integration-gates) هو المرجع الحالي لما نحتاجه من كل تراك، بما في ذلك تحسين سعودي محلي، الخصوصية، والمقاطعة. B v0.6 نفّذ Qwen على عروض حقيقية في Sheets/Docs (grounding مستقل 0/2؛ نجاح 1/2 تحت إشراف بشري). D نشر Intent Bridge ونتائج text-only (80/100 development، سعودي 26/40، stress 5/10)، ولم يثبت voice/desktop. معمارية A Windows-first مقترحة ولم نجد فرع A منشورًا عند المراجعة. **P0:** توافق عقد مهارات B الديناميكية، Runtime A فعلي، Intent + slot transaction من D، وتجربة متكاملة على مهارة مكتسبة غير موجودة في الكتالوج الثابت. Gemini Live اختياري سحابي، وليس تشغيلًا محليًا. لا ندمج تراكات الفريق أو نغيّر عقد v0.3 قبل الاتفاق.

| المكون | حالة 23 ديسمبر | بوابة الإكمال |
|---|---|---|
| Symbolic state, planner, intent revisions | منفذ؛ اختبارات برمجية ناجحة | ربط الحالة الحقيقية وإثبات التكيف |
| Shared Brain + knowledge store | منفذ داخل C | اعتماد composition root في التطبيق |
| Continual Learning | تخزين/مراجعة/تعليق التناقضات منفذ برمجيًا | تعلم من تشغيل حقيقي وتعميم مستقل |
| B/D v0.3 adapters + RuntimeDriver | منفذ لنطاق browser fixture فقط | A/D runtime/policy حقيقيان وبيانات B فعلية |
| Interrupt Handler | إغلاق gate + exact-action cancel request + reconciliation + حماية capture race منفذة، 11 اختبارات لمسار interrupt | ربط A/D واختبار المقاطعة الفعلية وزمنها؛ ليس إصلاحًا لدقة Qwen |
| Dynamic Skill Registry (internal) | منفذ داخل Brain؛ حفظ ومراجعة مستقلة واكتشاف بإصدار محدد | ربط سجل المهارات مع B/D ومراجعة القدرات الفعلية |
| Dynamic skill interoperability (wire) | **مقترح**؛ لا dispatch مباشر من السجل | اتفاق الفريق على العقد وربط A وتحقق حقيقي |
| Qwen + Brain ablation | Full v2 حقيقي 56/56؛ 18/28 مقابل 17/28، خفض زمن الحالات المشتركة 62.9% | تقييم desktop مع A/B/D، لا استنتاج تفوق عام |
| Qwen + Arabic inference داخل C | Full v2: 22/28 initial intent، تعثر URL في 6، الإلغاء 2، تعديل الاسم 2 لكل مسار | ربط D واختبار نوايا محجوبة وإيقاف فعلي |
| Desktop streaming + end-to-end | **لم ينفذ داخل C** | تشغيل فعلي على macOS/Windows |
| Public deployment | **غير مكتمل** | تثبيت قابل للاستخدام، خصوصية وتقييم |

**آخر تحقق محلي:** 133 اختبارًا برمجيًا ناجحًا (منها 20 لاختبار dynamic integration؛ الـ 113 السابقة ما زالت ناجحة). سيناريوهات البرمجيات السابقة: adaptive 100/100، fixed-order 20/100؛ المجموعة مبنية عمدًا على 80% بدايات جزئية، و20 حالة مشتركة ناجحة بلا فرق في عدد الإجراءات. هذه ليست نتائج Desktop أو Qwen أو SkyDive، ولا تصلح لإعلان التفوق. بيئة C الحالية ليست Mac/Windows حقيقيين ولا تحتوي Chromium عاملًا أو GPU/أوزان Qwen.

| Metric | كيف نقيسه في المنتج |
|---|---|
| Task Success / Generalization | نتيجة مستقلة من الملف/التطبيق، مهارة جديدة وحالات محجوبة |
| Replanning / Revision Success | الشرط المصحح بالضبط، بلا تنفيذ أمر قديم جديد |
| Continual Learning Gain | مهمة محجوبة قبل وبعد التعلم مع نفس model/runtime |
| Action Efficiency / Latency | عدد الإجراءات واستدعاءات النموذج وزمن p50/p95؛ نفس حدود المقارنة |
| Arabic Intent/Grounding | صحة المعاملات/المرجع/التصحيح بالعربية ولهجة سعودية وإنجليزية |
| Safety & Privacy | منع الأثر غير المصرح، عدم بدء إجراء stale، أثر الإلغاء المرصود |

الأداة [runtime_metrics.py](evaluation/track_c/runtime_metrics.py) تستقبل سجلات نتائج فعلية موثقة عند التكامل. التقييمات الاصطناعية تظل منفصلة عن نتائج المنتج. لا نستخدم بيانات الضبط نفسها كحالات تقييم محجوبة.

## 9. Contract decision and handoff

المصدر الحالي v0.3 ثابت (نسخته المرجعية للاختبارات [هنا](tests/track_c/fixtures/SkyGlide_Contracts_v0.3.json)). التوسعة مطلوبة لتمثيل skill IDs والخطط والشروط الدلالية الجديدة؛ لا نوسع حقول الصلاحيات أو نثق بخطوات حرة يولدها المودل. تم بناء سجل التعريفات والمراجعات وربطه داخليًا بالمخطط؛ تفعيله عبر wire في المنتج ينتظر اتفاق العقد وربط Runtime A. اقرأوا [Dynamic Skills RFC](docs/track_c/DYNAMIC_SKILLS_RFC.md) قبل تغيير التكامل.

**Maintainers:** عند كل تغيير لمسار C حدّثوا (1) جدول الواجهات إن تغير شيء، (2) ما المطلوب من A/B/D وما يقدمه C، (3) حالة المكون ونتائج الاختبار بتاريخها، (4) أي قرار أو قيد جديد. لا تستخدموا هذا الجدول لتقديم نتيجة لم تُنفذ فعليًا. أي تفاصيل تقنية موسعة توضع في docs، لا تراكم checkpoints في README الرئيسي.

## 10. Technical references

- [Engineering history — التفاصيل والواجهات السابقة، أرشيف تاريخي](docs/track_c/ENGINEERING_HISTORY.md)
- [Dynamic Skills RFC — مقترح يحتاج موافقة الفريق](docs/track_c/DYNAMIC_SKILLS_RFC.md)
- [NeoCognition — Continual learning is world modeling](https://neocognition.io/blog/continual-learning-is-world-modeling): استلهام بناء معرفة رمزية قابلة للتحديث من العمل.
- [Inkling 2 Mini](https://thinkingmachines.ai/news/inkling-2-mini/): معمارية النموذج Looped Transformer؛ النظام الذي يضيف فوقه SWM مفهوم مختلف يمكن جمعه معها. لم نكرر تجربتهم.
- [Agent S](https://arxiv.org/abs/2410.08164): الخبرة والتخطيط وGUI grounding.
- [Qwen3-VL-4B](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct): مودل بصري لغوي مرشح للمكونات المرتبطة.
