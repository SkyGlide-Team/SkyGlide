# Explorer v0.4 — عقد اختبار مشترك بإشراف محلي

**ليس نشرًا إنتاجيًا ولا إثباتًا لقبول Windows المشترك.** يبقى العقد
`SkyGlide_Contracts_v0.4_DRAFT.json` و`DraftValidator` مقفلين للمهارتين،
ويبقى Chrome v0.3 دون تعديل. هذه نسخة محدثة من D commit 6146725؛ تم تثبيت مرجع A الجديد فقط دون فتح الإنتاج.

## المصادر والحدود

- A: `1b384228e8a37458f80b30102ee16197f641ca6b` (PR #3)، من Git archive المرفق.
  تمت مقارنة الملفات الستة المثبتة بعد توحيد CRLF إلى LF؛ خمسة لم تتغير.
  بصمة `skyglide/explorer.py` الجديدة تطابق تقرير A:
  `327c40d49075092a30ec8c2c26fb86fe0906f4aa2b1e95958a7f33547cfee5d8`.
  التغيير ينتظر تحقق نتيجة البحث المتأخرة بعد type_filename؛ لا يفرض Enter.
  راجعنا أيضًا إصلاح A للبث (stream.py وrecording.py): إعادة الاشتراك في النافذة
  نفسها للتحقق من حدث native جديد، مع المحافظة على التحقق من الهوية والتركيز والموافقة.
  البصمات الستة ليست بصمة لكل ملفات A؛ على C تثبيت commit الكامل في حزمة القبول.
- C: مرجع v0.3 الأصلي 2df9cb5 محفوظ دون تغيير؛ نسخة fixture عند e4023a6 تطابق بصمة v0.3 الأصلية byte-for-byte. ربط C البرمجي تحت e4023a6 موجود ويحتاج القبول المتسلسل على Windows.
- A أعلن نجاح Windows المحلي ونجاح السيناريوهات المشتركة الخمسة متفرقة؛ القبول المتسلسل على Windows لم يكتمل. لم نشغل Windows أو Gemini في بيئة إعادة التثبيت.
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
& $py -B .\integration\contracts\v04_draft\test_repin_v04.py
& $py -m pytest -q .\integration\contracts\v04_draft\test_supervised_v04.py
```

النتيجة المحلية الأصلية عند 423e6b9: 21 اختبارًا للمسودة و13 اختبارًا للـValidator.
24 اختبارًا أصليًا من A (`test_explorer.py` و`test_explorer_runtime_port.py`) نجحت
مع المسودة الأصلية. الاختبارات الجديدة تستعمل RuntimePort الحقيقي من A
وExplorerBackend التجريبي المملوك لـA، مع مجلدات حقيقية مؤقتة؛ **ليست محاكاة بديلة
للمكون المنتج وليست Windows Explorer حقيقيًا**. لم يتم تشغيل C v0.4 أو B
model inference أو Gemini Live. لم يتم إجراء merge/push.

القبول المشترك المطلوب بعد C: التصحيح وإبطال الموافقة، STOP قبل الإنشاء،
STOP بعد الإنشاء قبل تثبيت الاسم مع partial_creation، STOP بعد التثبيت،
البحث بعد type_filename بلا Enter عند التحقق. ثم توثيق نتيجة واجهة D.

## نتيجة إعادة التثبيت (1b38422)

- 21/21 اختبارًا للمسودة و3/3 اختبارات repin جديدة، تشمل فحص تغير أي من الملفات الستة ورفض opt-in غير الصريح.
- مساواة JSON للنسخة القديمة بعد تغيير A_commit فقط؛ لا تغير في أي قيد أو واجهة أو ترخيص.
- 5/5 حالات عبر C shared_explorer.py عند e4023a6، مع A RuntimePort الفعلي وExplorerBackend البرمجي الأصلي من A: STOP قبل الإنشاء، STOP بعد الإنشاء، التصحيح، البحث، الالتباس. لا Native Windows ولا Gemini.
- تحقق البحث المتأخر دون Enter باستخدام ExplorerAdapter الفعلي وfixture A الأصلية.
- pytest غير متاح في بيئة إعادة التثبيت وتعذر تنزيله؛ لذلك لم نعد تشغيل 13 اختبارًا pytest للـSupervisedContract هنا. يجب تشغيلها على بيئة الفريق قبل اعتماد الرفع.
- C source archive المرفق لم يتضمن مسار bc_handoff أو intent catalog؛ في إعادة اختبار C البرمجي استُخدمت النسخة السابقة من catalog (2df9cb5)، وعقد v0.3 المثبت الذي يطابق fixture C الحالية بالبايت. استُخرج class ExplorerBackend الأصلي من اختبار A بدون تعديل سلوكه لتشغيل Runner دون pytest. يلزم checkout كامل في قبول الفريق.
- SHA256 لملف Schema المولد (LF): `e27cf937923c4d691c698c387bc7e513ab104616801d7a47e1a367b1b7629304`.
- C مسؤول عن مراجعة proposed-C-runner.patch وتحديث pins وإعادة بناء Windows kit. لا تعديلات على A أو C ولا تفعيل إنتاجي.
