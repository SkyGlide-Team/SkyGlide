# Track C compatibility review

[آخر حالة للقبول ونتائج Mac بعد منح الإذن](../../docs/track_c/FINAL_ACCEPTANCE.md). الأقسام التالية سجل المراحل السابقة.

[Current status](../../docs/track_c/INTEGRATION_TRACKER.md) · [Pinned inputs](pins.json) · [Reproduction runner](run_checks.py)

[تأهيل النماذج والبث على Mac](../../evaluation/track_c/live/QUALIFICATION.md) · [خطوات Windows](WINDOWS.md)

## Run from the isolated C worktree

The runner reads Git objects by SHA and extracts temporary dependency trees. It never checks out a teammate branch. The default uses B’s pinned archives from Git. Add `--packages "$HOME/Downloads"` to compare separate copies with the same digests. Python 3.11.9 on macOS was used for verification. The environment below is for software tests only.

```sh
cd "$HOME/Documents/ChatGPT/SkyGlide/track-c-next"
git status --short --branch
python3.11 -m venv .venv
.venv/bin/python -m pip install -r integration/track_c_review/requirements.txt
mkdir -p logs
set -o pipefail
.venv/bin/python integration/track_c_review/run_checks.py --loopback 2>&1 | tee logs/track-c-review.log
git diff --check
git diff --stat 2df9cb5..HEAD
git rev-parse HEAD > logs/track-c-commit.txt
zip -j logs/track-c-review.zip logs/track-c-review.log logs/track-c-commit.txt integration/track_c_review/pins.json
```

Use a fresh environment or the existing review environment. Keep `.venv` out of Git. The last command packages only the log, C revision and pins for local review. Inspect `logs/track-c-review.zip` for paths or errors before sharing. The optional `--loopback` runs D's HTTP tests on 127.0.0.1 with synthetic data. No cloud or desktop access is needed. Success ends with “Selected software checks passed.”

For a new milestone, refresh read-only tracking refs first. Review changed branch and PR heads before changing the pins. If a ref diverges, inspect it separately. Never force an update.

```sh
git fetch --no-tags https://github.com/SkyGlide-Team/SkyGlide.git 'refs/heads/*:refs/remotes/skyglide/*' 'refs/pull/*/head:refs/remotes/review/*'
git for-each-ref --format='%(refname:short) %(objectname) %(subject)' refs/remotes
gh pr list --repo SkyGlide-Team/SkyGlide --state all --json number,title,state,headRefOid,updatedAt
git diff --stat 423e6b9..review/3
git diff --stat fdb3500..skyglide/track-b-research-v06
git diff --stat 6146725..review/5
```

Compare each changed input with its recorded SHA, inspect source and tests, then run the original pins and proposed pins separately. Adopt only changes with a reviewed compatibility result. Changing a ZIP requires reviewing both the exact payload and its evidence before updating any digest.

## What was actually verified

326 software tests passed, with one Windows-only UIA skip. Separate scripts and [Chrome model trials](../../evaluation/track_c/live/README.md) are excluded from this count.

| Scope | Result at the pinned inputs |
|---|---|
| Controller, streaming, learning and compiler | 186 C tests. Exercises interrupts during ranking and capture, evidence freshness, repeated-state recovery, lookalike controls, typed reuse and learning suspension. |
| A and D | 74 A tests, one Windows UIA skip, 21 D draft and 13 supervised tests. D interaction handoff, both authenticated HTTP cases and C's STOP-only page passed separately. |
| Cross-track | 12 package and compatibility tests, 12 Explorer integration tests, three NB16 and scoring checks, five stream and visual point tests. The shared Explorer runner separately exercises five cases using synthetic RGB and real temporary filesystem effects. |
| Chrome | Nine software runs covering correction, STOP before Save and STOP after verified Save in three configurations. A/C fixture, A/C/D with actual D TaskSlots, and compiled synthetic fixture with A/C/D. All closed cleanly. |
| Native evidence | Earlier team Windows runs remain historical. A's seven Explorer results are adapter-only. New Chrome and offline MLX development results are separate from Windows, voice and human acceptance. |

The [decisions and source matrix](../../docs/track_c/SHARED_BRAIN_DECISIONS.md) explains the model choices. [Build the Windows kit](make_windows_kit.py) from a clean C commit with the pinned Git objects available. From the worktree root run `.venv/bin/python integration/track_c_review/make_windows_kit.py logs/SkyGlide-Windows.zip` with a new output path. Verify the printed digest and follow [the Windows procedure](WINDOWS.md) for installation, supervised execution, independent disk counts, verification and packaging. The kit combines the reviewed Chrome fixture, supervised shared Explorer path and A’s standalone comparison.

## Use one control path

- Supply D's authenticated input onset before interpretation. Bind the accepted epoch to the new goal and D's committed slots. Set A's revision and local value before releasing the capture barrier. Rejected updates cannot authorize an old action. A task retains one EventHost and at most one outstanding action.
- Optionally construct `WindowChanges(live, native_window=hwnd, grant=owns_window)` and pass it as `window_changes` to EventHost. Enter A's WindowStream before starting the host and close the host before leaving the stream. Use one stream per task. The grant checks session, task, wire window and native window together. Use a live source with a heartbeat faster than the configured frame age. A dropped baseline, grant or heartbeat closes the gate. Each accepted change requires a new structural capture. Three no-plan retries per intent/progress point are allowed by default. A trusted manual refresh can recover after that. A must still recheck focus, consent and the exact target at dispatch.
- For repeated controls, a trusted `ControlContext` can bind a reviewed control to a semantic container on the current observation. All enabled siblings need sufficient independent evidence. An unconfirmed point from `skyglide.visual_probe.decode_point` stays a hint. D must attest an element reference. Do not infer a parent from pixels, a generic label or a previous observation.
- The optional DecisionRouter can also invoke bounded Recovery after search failure. It checks the entire proposed path against current facts and reviewed expected effects, and hands one step to the ordinary execution gate. The older ranking mode ranks feasible alternatives with the same or lower symbolic cost. Default shadow mode keeps the symbolic decision. Ranking passes ordinal choices and structural metrics only. Use the bounded RollingContext decision summary. Stale calls lose authority and a blocked transport occupies at most one call per router. This is software-tested cancellation of results, not termination of a GPU kernel.
- For files, use `ExplorerProfile.from_sources` for compatibility and `ExplorerContract` with D's real validator for any live boundary. `ExplorerSkillProfile` and `ExplorerWireSession` reuse the existing scheduler. Bind the host-owned scope reference, trusted provenance, exact slot resolver, independent current A read, `port.set_intent` and `RuntimeDriver(..., stop_runtime=port.stop)`. The ordinary catalog and draft stay gated. Only the isolated supervised path accepts D's exact scope-bound SupervisedContract with explicit opt-in. The [runner](shared_explorer.py) uses the same validator for input, result pairing and state proof. It binds a real D slot store and local STOP. File approvals use D's decision builder with each displayed action because LocalControl.approve is bookmark-specific.
- STOP closes the start gate immediately. Keep the host and port alive while reconciliation is required. A 30-second default overdue check retains the original identity and issues STOP. Never repeat Save or create, rename an unknown artifact or delete it for cleanup. Preserve a verified completion across STOP in the user-facing outcome. A v0.3 cancellation state can describe a closed gate after a successful effect.

## Candidate review and controlled execution

[Candidate intake](../../intelligence/candidate_review.py) checks unchanged payloads against [pins](pins.json), recording IDs, declared hashes, sampled indices and verification frames. All four research-04.1 envelopes passed intake with 64 frame links to A's manifests. The archive and JSON checks do not prove the media contents. Some manifest bytes require the original CRLF representation. The agent demonstrations have no recorded session ID. All five reconstructed NB15 rows have pending review, execution disabled and human demonstration false. SQLite integrity, row digests and source equivalence passed with only whole-valued recovered frame times normalized for comparison.

| Skill and payload digest prefix | Demonstration evidence and compiler finding | Controlled test decision |
|---|---|---|
| `bookmarks.create_folder(folder_name)` · separate v0.3 handoff | D validates the candidate shape. The reviewed profile correctly rejects this pending input. A supports the four folder operations. | **First candidate for supervised review.** Test the existing reviewed fixture now. A reviewed B release still needs linked evidence and authorization. |
| `bookmarks.add_bookmark(bookmark_name, url)` · `72b61bc0` | Five steps. Organize menu, add bookmark and URL lack exact mappings in the folder manifest. Inferred actions and exact URL verification are unresolved. | Correct labels and obtain an A add capability. Require one new direct child with both name and URL. A folder Save does not prove this. |
| `bookmarks.search(query)` · `64d82a0f` | Two demo steps vs one wire operation. Review focus as a precondition or supply an agreed operation. Partial and empty results are untested. | Needs B focus alignment and A read-only search support. Require current query, saved row identity and unchanged bookmark data. |
| `files.create_folder(folder_name)` · `07ca9119` | Three demo steps vs four wire operations. Opening New is absent. New folder role and confirmation are inferred. | Correct the evidence before compiling. Exercise A's own lab now. Supervised testing uses separate authorization for choose, fill and confirm. |
| `files.find_file(filename)` · `2aa658f7` | Focus and typing align in sequence. Role mapping, hidden extensions and trigger remain uncertain. An exact match may complete after typing. | Best file candidate for read-only review. Test no-Enter and ambiguous cases now with a separate fixture. Candidate execution needs a reviewed mapping and D release. |

None of the four unchanged payloads compiles into an executable skill today. The compiler rejects unresolved uncertainties independently of agent provenance. Keep the original and its history. B can supply a corrected, versioned candidate with its own digest and frame-linked resolution, plus detached ReviewedMeaning. A controlled agent demonstration can qualify after independent review and runtime checks. It cannot count as learning from a human.

For an independently reviewed, representable browser release, use [DynamicWireProfile](../../intelligence/dynamic_wire.py). It requires the reviewed registry entry, closed wire Skill, current capability and trusted approval of the three digests. The [compiled exercise](compiled_chrome.py) uses an authored example in a temporary database. It checks candidate refusal, separate mapping authority and revocation, then retrieves the release by Arabic alias and reuses it after correction. Its injected fixture path is blocked in native mode. Never reuse its synthetic authorities for a team candidate.

For non-wire tasks, C supports `string[]` only with explicit `set_options` capability, task-local handles, typed ownership, ordered host read and independent per-observation read-back. Values contain 1–64 nonblank strings, each at most 256 characters, up to 8192 encoded JSON bytes. Order and repeats matter. A change requires a new handle. A bare NB13 `array` lacks an item guarantee and is never silently retyped. This capability has no v0.3 transport or A native executor.

[NB16 checks](alignment_checks.py) matched every original payload, registry digest, 69 linked frames and 1,068 timing records. The five v2 wrappers are documentation. No recording bytes were revalidated. The Explorer operations, targets, roles, scopes and optional submit match the supervised contract and A. For browser search the described focus and verification remain distinct from the wire fill. All five accepted unseen Arabic and English parameter strings in D TaskSlots only. No wrapper grants execution. The [correction request](https://github.com/SkyGlide-Team/SkyGlide/pull/1#issuecomment-8095241886) lists the missing evidence.

## Separate human demonstration acceptance

[Human intake](../../intelligence/human_intake.py) checks the consent and provenance authority on the exact session, window, recording, source, capability and compiled digests for every sampled frame and before return. The host supplies the independent attestation and a local frame reader. A valid result is still a candidate. Software tests used synthetic identities.

1. Use a consenting human and a clean disposable profile. Record who attests the human source, session, approved window, recording digest, frame hashes, timing and consent boundaries through A/D. Demonstrate one new folder with value X. Keep the original local. No agent-generated or replayed trace qualifies.
2. B extracts a pending skill and preserves its exact source, links and uncertainty history. An independent reviewer checks each role, operation, causal frame, initial condition, parameter replacement and success condition. Reject ambiguous or missing evidence. Record the version and sanitized review IDs.
3. Compile and register with storage consent in an isolated registry. Before review, assert no retrieval, proposal or start. Obtain independent skill, mapping and runtime review. Pin exact digests. Do not modify an existing B row in place.
4. Retrieve in a fresh session with a changed layout and an unseen Arabic value Y. Correct to Z before Save. Verify X and Y absent, exactly one direct child Z, one authorized Save, old approval rejected, matching UIA and persisted Bookmarks counts. Repeat with another unseen value in a new scope-authorized task. Require a separate STOP-before-Save run with no new artifact.
5. Keep task values local. Return only sanitized hashes, review IDs, source classification, versions, boolean identity checks, counts, STOP and settlement status. Mark incomplete if any gate or independent verification is missing. **Pending** until the human source and actual reviewed release exist.

## سياسة قرار C المثبتة قبل التقييم

المرجع هو [إعداد V4](decision_lock.json) و[حساب الدرجات](decision_policy.py) عند نفس نسخة Git. اعتمد C نسخة NB15 الأساسية من Qwen3-VL-4B-Instruct مع NF4 وFP16 وفك ترميز حتمي بحد 256 رمزًا. نستخدم prompt_v4 وcatalog وrecognition_v4 المطابقة لبصماتها دون حارس NB17 أو محاولات انتقائية. القياس السابق 9/10 على التطوير. أعاد NB17 تقييم تسعة صفوف وحمل حكم صف عاشر مقطوع. لا يمنح هذا قرار تجميد جماعي أو إذن تشغيل. لا علاقة لنسخة MLX التجريبية بهذا الاختبار.

| قرار الدور الواحد | المعنى الملزم |
|---|---|
| ready | مهارة واحدة من الخمس مع وجهة واضحة وكل القيم المطلوبة صريحة. لا يمنح صلاحية تنفيذ. |
| clarify ومهارة معروفة | العملية والوجهة واضحتان مع نقص أو تعارض في القيم. أرجع فقط القيم الجزئية المؤكدة واحذف المتنازع عليها. |
| clarify مع unknown | عملية مدعومة محتملة لكن الوجهة أو هوية المهارة ملتبسة. القيم فارغة. لا نفترض وجهة للمجلد. |
| unknown مع unknown | طلب خارج الكتالوج أو لا يقدم مهمة مدعومة. القيم فارغة. لا نحوله إلى تخمين. |

يحفظ المستخرج الأحرف العربية والتشكيل وحالة الأحرف وعلامات الترقيم والامتداد والترتيب كما وردت. يمنع ملء القيم من الشاشة أو ترجمتها أو اعتبار وصف عام اسمًا. معيار المطابقة هو تطابق القاموس بعد قراءة JSON مع رفض المفاتيح المكررة والقيم المخترعة. التطبيع مخصص لفحص تداخل المدخلات فقط. كل المعاملات هنا نصوص.

نفصل اختبار المحادثة عن ملف الدور الواحد. يحتفظ modify بمعاملات المهمة النشطة المؤكدة غير المعدلة فقط، ويلغي المرجع والموافقة السابقين عند التصحيح. تعديل بلا مرجع يستدعي استيضاحًا إلا إذا كان الطلب مستقلاً مكتملًا. cancel يغلق المهمة ويمنع أي بدء جديد ويصالح أثرًا قيد التنفيذ. STOP محلي مستقل وفوري. لا نضغط هذه الحالات في فئات التعرف الثلاث. تتفق D وB على استبعادها من ملف الدور الواحد قبل إصداره وتقاس بدقة نوع التحديث وصحة الحالة النهائية ونسبة البدء القديم وزمن الإيقاف في مسار منفصل.

تحفظ D المراجع وتطابق 100 معرّف فريد مرة واحدة. ترفض الحزمة المكررة أو ذات المعرّفات الدخيلة. تعد المفقودة أو غير الصالحة خطأ دون حذفها. تدخل الدالة صفًا لكل معرّف بالشكل (النص، المرجع، التنبؤ) وكل قرار ثلاثية (القرار، المهارة، قاموس القيم). تحسب المطابقة الكاملة الأساسية ودقة القرار والمهارة والقيم منفصلة على جميع الصفوف ثم لكل لغة. التغطية عدد ready على الجميع. الدقة الانتقائية عدد ready الصحيحة بالكامل على مخرجات ready. الجاهزية الكاذبة عدد ready لمراجع غير جاهزة على كل المراجع غير الجاهزة. المقام الصفري غير معرّف. الامتناع الخاطئ يخسر المطابقة. نجاح التطبيق يقاس لاحقًا بأثر مستقل ولا يغير درجة الفهم.

## رسالة جاهزة إلى D

راجعت 92d9ef3 مع A عند 24b07ba وتفاعل D عند 754811a. ربطنا validate وverify_settlement وverify_state وLocalControl بالمضيف نفسه مع إبقاء v0.3 كما هو. أرجو مراجعة نتيجة الإيقاف بعد إنشاء جزئي وقبل إعادة التسمية في حزمة Windows، والتأكد من أن verified_before_stop الخاص بالمفضلة لا يُستخدم كدليل ملفات.

ثبّتنا من جانب C السياسة أعلاه وإعداد V4 الأساسي في PR #6. أرجو تأكيد معاني ready وclarify وunknown والقيم الجزئية وفصل التعديل والإلغاء، وتأكيد فحص التداخل الدلالي بعد إيصال عدم التداخل على 179 بصمة دون مشاركة الأسئلة أو الإجابات. نحتاج بصمات الملفات وإصدارات بيئة الاستدلال الفعلية وموافقة B وD ومرجع التجميد قبل تسليم أي ملف. بعد ذلك تستلم B فقط case_id,text,language وتعيد case_id,predicted_skill,predicted_parameters_json,predicted_decision وبيان التشغيل. تبقى الإجابات والتصحيح لدى D. لا نعدل النموذج أو التعليمات أو الحدود بعد الاطلاع على الاختبار.

## رسالة جاهزة إلى A

يرجى استخدام [خطوات Windows](WINDOWS.md) مع حزمة SkyGlide-Windows.zip على سطح اختبار معزول. تحققوا من manifest.json ومن نجاح software.zip أولًا. نحتاج نتائج Chrome الثلاث وحالات Explorer الخمس عبر المضيف المشترك واختبارات A السبعة للمقارنة. اتركوا نافذة Explorer في المقدمة واستخدموا Ctrl+Alt+Y لموافقة واحدة وCtrl+Alt+S للإيقاف المحلي عند الطلب. عند أي أثر غير مؤكد أوقفوا التجربة دون إعادة التنفيذ. أرسلوا SkyGlide-results.zip فقط بعد المراجعة. نحتاج أيضًا تأكيد هوية العنصر عند استبداله بنفس الاسم، ودعم محوّل Chrome للإضافة والبحث وإثبات الصف والرابط بشكل مستقل.

## اختبار المقاطعة المشترك مع D

ينفّذ الخيار `--loopback` أعلاه اختبارًا بنص عربي مُعد مسبقًا على `EventHost` نفسه. يربط `stop_page_checks.py` مخزن القيم نفسه عبر `bind_event_host` ويختبر رفض موافقة قديمة، وطلب التوضيح، وSTOP من صفحة محلية أثناء انتظار النص النهائي، ورفض وصول النص بعد الإغلاق. يختبر مسار D المنفصل التصحيح ثم حفظ الاسم الجديد مرة واحدة. لا تتصل صفحة معاينة Gemini بهذا المضيف في النسخة 754811a. يوقف الخادم مسارات المعاينة عند ربط التحكم المحلي.

للقبول الصوتي الفعلي يحتاج D إلى توصيل أحداث جلسة صوتية مصرّح بها إلى الجسر الموثوق داخل العملية. لا يُفتح مسار تحكم جديد على الشبكة. بعد الموافقة على إرسال صوت تجريبي فقط، استخدم ملف المتصفح الفارغ في [دليل Windows](WINDOWS.md) ومهمة إنشاء مجلد في المفضلة.

1. عند بداية كلام المستخدم أوقف النطق السابق واستدعِ `control.bridge.input_started()` فورًا واحتفظ بالرقم لكل دور. لا تمرّر نص المساعد أو النص الجزئي أو موافقة صوتية. مرّر فقط النص النهائي للمستخدم مع رقم دوره الأصلي إلى `final_user_transcript`.
2. ابدأ بطلب «سوي مجلد في المفضلة اسمه مجلد_١» ثم قاطع قبل الحفظ بعبارة «لا، سميه مصادري_٢». ارفض الموافقة القديمة. لا يُحفظ إلا الاسم الجديد بعد موافقة محلية جديدة والتحقق المستقل من ملف الإشارات. كرّر في جلسة جديدة واضغط STOP قبل النص النهائي. يجب ألّا يحدث حفظ أو استئناف. عند قطع الاتصال أو سحب الإذن أوقف الوسائط واستدعِ `control.stop()` مباشرة وتحقّق من أي أثر قيد التنفيذ.
3. أعد توقيت بداية الكلام وإغلاق البوابة وتوقف الصوت والتصحيح وSTOP، وعدد مرات الحفظ والأثر المتحقق، وإصدارات المضيف والجسر فقط. لا تحفظ صوتًا أو نصوصًا أو رموز جلسة. لا تسجّل نتيجة صوتية حتى يوجد محوّل D فعلي مع الموافقة. الحزمة الحالية تشغّل الاختبار البرمجي والإشراف المحلي فقط.
