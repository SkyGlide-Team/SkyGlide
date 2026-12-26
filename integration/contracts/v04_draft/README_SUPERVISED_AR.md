# Explorer v0.4 — عقد اختبار مشترك بإشراف محلي

**ليس نشرًا إنتاجيًا ولا إثباتًا لقبول Windows المشترك.** يبقى العقد
`SkyGlide_Contracts_v0.4_DRAFT.json` و`DraftValidator` مقفلين للمهارتين،
ويبقى Chrome v0.3 دون تعديل. هذه إضافة منفصلة فوق D commit a6d79a3.

## المصادر والحدود

- A: 423e6b9 (PR #3)، إعادة تطبيق diff المصدّر من Git والتحقق من 11 post-image blob IDs.
  ثبتنا SHA256 لمصادر RuntimePort/Adapter/Windows/Capability Manifest/Contract.
- C: 2df9cb5؛ مرجع v0.3 مثبت ببصمة العقد. C لم يدمج WireSession v0.4 بعد.
- A أعلن نجاح قبوله المحلي على Windows. لم نعد تشغيل Windows الأصلي في بيئتنا.
- B Candidates لا تصبح reviewed أو قابلة للتنفيذ نتيجة قبول JSON.

## واجهة الربط

`SkyGlide_Contracts_v0.4_SUPERVISED.json` هو العقد المحدود للمهارتين فقط.
`supervised_v04.SupervisedContract` يفحص تطابق العقد المولد مع نسخة A المثبتة
ومرجع C، ويتطلب opt-in صريحًا، session/task/window/scope/skill واحدة.
`validate(message)` يعيد الرسالة نفسها أو يرفضها، فيطابق واجهة A
`ExecutableContract`. لا تمنح هذه الدالة موافقة ولا تحل المراجع المحلية.

على **الـHost الموثوق الذي يمتلكه A/C** إنشاء هذا الكائن باستخدام
`base_path` و`a_root` الفعليين و`session_id, task_id, window_id, scope_ref,
skill_id, supervised_test=True` من جلسة اختبار واحدة مع مجلد قابل للتخلص منه.
ثم يمرره إلى `ExplorerRuntimePort(..., contract=contract, check_approval=local_approval_check)`.
لا تستخدم callback ثابتًا في التنفيذ الفعلي. لا تطبع المسار أو الاسم الخام.
تحديد نطاق أو قيمة Boolean لا يمنح صلاحية استخدام جهاز المستخدم.
ربط الـHost المحلي الفعلي وتدفق الجلسة مسؤولية C/A، لا ننشئ Runner بديلًا.

- `open_new_menu`: دون موافقة.
- `choose_new_folder`: أول أثر على القرص، يحتاج موافقة.
- `fill_folder_name`: يتطلب موافقة على مستوى wire كما يطبق A رغم عدم وجود mutation محلي مستقل.
- `confirm_folder_name`: موافقة مستقلة للإجراء الحالي.
- `focus_search` و`type_filename`: دون موافقة.
- `submit_search`: اختياري، ويتطلب موافقة wire إذا كان مطلوبًا.
- عند STOP: C يستدعي إيقاف الـRuntimePort ويستهلك settlement قبل عرض الحالة.
- `verify_settlement(action,result,after,current_slot_ref=...)` يتحقق من ارتباط
  الإجراء والنتيجة والملاحظة والأثر. يجب تمرير slot الإجراء الذي يجري تسويته
  لا اسم النية الأحدث عند تصحيحها.
- `verify_state(state,observation)` يتحقق من دليل partial_creation أو اكتمال
  المهارتين. C مسؤول عن تمرير الملاحظة الفعلية الموثوقة والتأكد من أحدث revision
  وعدم تخطي lease/approval. هذه الدوال ليست إثباتًا مستقلًا لمصدر دليل مزور.
- فتح الصلاحية الإنتاجية أو دمج C أو تعديل A ليس جزءًا من هذه الإضافة.

## اختبارات قابلة لإعادة الإنتاج

من جذر D worktree. مسارا A/C يجب أن يكونا checkout للنسخ المثبتة أعلاه:

```powershell
$env:SKYGLIDE_A_ROOT = $aroot
$env:SKYGLIDE_C_ROOT = $croot
$py = ".\.venv\Scripts\python.exe"
& $py -B .\integration\contracts\v04_draft\test_v04_draft.py
& $py -m pytest -q .\integration\contracts\v04_draft\test_supervised_v04.py
```

النتيجة المحلية: 21 اختبارًا للمسودة و13 اختبارًا للـValidator الجديد.
24 اختبارًا أصليًا من A (`test_explorer.py` و`test_explorer_runtime_port.py`) نجحت
مع المسودة الأصلية. الاختبارات الجديدة تستعمل RuntimePort الحقيقي من A
وExplorerBackend التجريبي المملوك لـA، مع مجلدات حقيقية مؤقتة؛ **ليست محاكاة بديلة
للمكون المنتج وليست Windows Explorer حقيقيًا**. لم يتم تشغيل C v0.4 أو B
model inference أو Gemini Live. لم يتم إجراء merge/push.

القبول المشترك المطلوب بعد C: التصحيح وإبطال الموافقة، STOP قبل الإنشاء،
STOP بعد الإنشاء قبل تثبيت الاسم مع partial_creation، STOP بعد التثبيت،
البحث بعد type_filename بلا Enter عند التحقق. ثم توثيق نتيجة واجهة D.
