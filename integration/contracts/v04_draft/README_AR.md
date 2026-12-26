# SkyGlide — Contract v0.4 DRAFT (مراجعة فقط)

**الحالة:** C اعتمد أسماء العمليات وControl IDs المقترحة، وطلب إدراجها في D. العقد لا يُفعّل تنفيذ مهارتي الملفات، لأن A لم يسلم RuntimePort وقبولًا فعليًا، وC لم يسلّم SkillProfile/WireSession الجديدين. لا تعديل لعقد v0.3.

## المصادر
- C: 2df9cb5، SHA256 لعقد v0.3: d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915.
- A: 52565db، حزمة SkyGlide-Explorer-UIA-Handoff.zip، بصمة 84424309ff0559e8988954eb9d4cc57a79b4378e7d6bcaf8888698a9781bcec5. أدوار وكلاسات UIA مرصودة على إصدار Windows واحد؛ ليست capability manifest.
- رد C: العمليات الأربع، أول mutation عند choose_new_folder، الإنشاء الجزئي، السماح بإكمال البحث بعد type_filename إذا تحقق الهدف.
- A يؤكد folder_lab/search_lab كأسماء نطاقات تجريبية لا تمثل صلاحيات. لا ترسل مسارات أو أسماء خام.

## شكل العقد المقترح للمراجعة
- Skill وAction وTaskState وStep وElement وFact والخطط والأدوار تتضمن العمليات الأربعة: open_new_menu, choose_new_folder, fill_folder_name, confirm_folder_name.
- المعامل folder_name إلزامي في Skill وحالـة النية، وAction يعتمد المعاملات المحددة للعملية وslot references. الخطوات قبل إنشاء المجلد تعتمد على scope وname availability من A/C، وليس Action وحده.
- الموافقة قبل choose_new_folder. مبدئيًا require approval كذلك لـfill_folder_name وconfirm_folder_name كخيار محافظ حتى يتأكد حد mutation الخاص بإعادة التسمية من A. الهوية مرتبطة بـintent_revision/plan_revision/action_id/observation_id/approval_id والجلسة والمهمة.
- **أسماء الحقول المقترحة من D للمراجعة مع A/C، وليست واجهة جاهزة من A:** explorer_folder_created، partial_creation، ExplorerEvidence وexplorer_evidence. الدليل يتضمن scope_ref وartifact_ref وobserved_name_ref وobserved_parent_ref وobservation_id وindependent_match_count=1، جميع الأسماء/المواقع مفصولة بمراجع محلية. عند STOP بعد إنشاء جزئي، TaskState أو ActionResult يعيد الدليل الفعلي، ولا يدعي إلغاءً كاملًا. إن كان غير متحقق، C يجب أن يوقف الإجراء ويعيد التسوية دون اختراع أثر.
- files.find_file يحتفظ بخطوات v0.3 عند مسار v0.3. في مراجعة v0.4، submit_search خطوة اختيارية بعد type_filename، والإكمال بعد خطوتين أو ثلاث يتطلب observation جديدًا ودليل document_found للـfilename وسكوب صحيح ونتيجة واحدة. لا Enter غير ضروري. لا تشغيل إذا الدليل ملتبس.
- يلزم اختبار A: ancestry لمربع البحث، تحقق مستقل من الاسم الكامل والمسار، العدد، إعادة التسمية/التصحيح/STOP، scope، تفادي إنشاء مكرر أو حذف تلقائي. C مسؤول عن ربط العمليات بالحالة، تجديد الموافقة، تسوية النتائج، التحقق وإعادة التخطيط.

## حدود المراجعة والاختبار
الملف JSON المحفوظ **يرفض** Skill/Action/TaskState للمهارتين المعلقتين وObservation الخاص بالملفات وActionResult الجزئي في v0.4. حتى تسمح المراجعة بمناقشة الصيغة، build_review يولّد شكلًا داخل الذاكرة فقط، وreview_shape_only وreview_state_evidence وreview_approval_identity تختبر صحة البنية والاتساق دون إصدار صلاحية. لا تستخدمها للتنفيذ. تحقق TTL/الهوية في المراجعة لا يمثل تحقق مصدر موثوق أو Runtime.
- الاختبارات 21: أمثلة عقد v0.3 وv0.4 للبنية القديمة، موافقة قديمة، عمليات مقيدة، إثبات جزئي شكلي، بحث بخطوتين أو ثلاث، دلائل ناقصة/مكررة، منع التنفيذ. نتائج محلية ناجحة باستخدام إعادة بناء A 52565db وC 2df9cb5 من diffs مطابقة لبصمات blob.
- لا تشغيل فعلي لـExplorer في هذه الحزمة؛ أمثلة الاختبارات الجديدة حالات عقد مصغّرة وليست بيانات Native أو بدائل عن أي مكون.

## أدلة التسجيلات
SkyGlide-Five-Recording-Evidence.zip: طابقت SHA256 لكل ملفات التوقيت الخمسة مع الفهرس، count وzero-based indices وتوقيت مرتب لكل تسجيل. المقاطع غير موجودة في ZIP، لذلك لم نتحقق من بصمات الفيديو نفسها أو محتواها المرئي من هذه الحزمة. العلامة Agent Demonstrations؛ session_id=null لأنه غير مسجل. لا تولّد Session IDs أو تغيّر المعرفات. مهارة bookmarks.create_folder الفعلية مرتبطة بـdemo_9cd90f85e4d84efab8ecf84d70623c59؛ يحدّث B ربط المرشح مع A وفق قاعدة استيراد متفق عليها، ثم يراجع أدلته.

## Windows PowerShell
في worktree track-d/contracts-v04-draft، مع تحديد مساري A وC المؤكدين:
```powershell
$env:SKYGLIDE_A_ROOT = $aroot
$env:SKYGLIDE_C_ROOT = $croot
& $py -B .\integration\contracts\v04_draft\test_v04_draft.py
```
المتوقع: 21 tests OK. لا commit/push/merge دون موافقة. لا تفعيل إلى أن يعتمد A/C أسماء الأدلة الجديدة، ويكتملا اختبارات القبول الفعلية.
