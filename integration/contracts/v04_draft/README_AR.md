# SkyGlide — مسودة عقد v0.4 المعزولة (Track D / C)

الحالة: **غير صالحة للتفعيل في النظام الحي**. عقد v0.3 يبقى كما هو.
- المصدر: C commit e10b302d1bf8aa6514d373b88f96686b04034b9f، الملف integration/bc_handoff/SkyGlide_Contracts_v0.3.json، SHA256 d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915.
- A commit 60624726314d6cfb0ffa71c97f42488688f13514: نسخة JSON مطابقة بنيويًا لعقد C، وValidator فعلي. لم نجد File Explorer adapter في هذه النسخة.
- أضيفت المنطقة المؤكدة من C: files.create_folder، application=files، folder_name string required، slot references. لا قيم مستخدم خام.
- Skill/Action/TaskState تحتوي المعرف في المسودة مع قيد رفض صريح (not)، حتى لا تقبل مسارات التنفيذ مهارة لم تستكمل عملياتها.
- Step/Element/Fact/x-operation-plans/x-control-roles لم تتغير، لأن عمليات A الفعلية غير متاحة. لا Placeholder ولا عمليات مختلقة.
- validator_v04_draft.py يتحقق من تطابق النسخة ثم يستخدم Validator A القديم على الدلالات القديمة فقط. لا يُسجل في EventHost ولا يُفعّل v0.4 في أي مسار.
- اختبار الأمثلة العشرين في trace الأصلي للنسختين، رفض raw slots/unknown/unsupported op، رفض stale approval والربط الخاطئ ورفض الموافقة وخلط النسخ: 12 اختبارًا ناجحًا محليًا.
- لا تُعد هذه الاختبارات دليلًا على إنشاء مجلد ملفات أو STOP فعلي في Explorer؛ تلك الاختبارات محجوبة.
- قبل تفعيل v0.4 يجب تحديد حقول الـAction/Step وElement وFact وخطة العمليات بالاتفاق مع A، وتحديث Validator A وC بالتنسيق مع أصحابها، وإثبات ربط ApprovalDecision بإجراء التنفيذ وإصدار النية/الخطة قبل أول أثر جانبي. مطلوب إثبات Windows native: إنشاء بالاسم الصحيح، تعديل الاسم وإلغاء الموافقة القديمة، STOP قبل أول mutation وبعد الحفظ الفعلي، رفض أي عملية غير مدعومة، دون استعمال mock.

## Windows PowerShell
في نسخة اختبار منفصلة من D مع .venv التي تحتوي jsonschema:
```powershell
$env:SKYGLIDE_A_ROOT = $aroot
$env:SKYGLIDE_C_ROOT = $croot
& .\.venv\Scripts\python.exe .\integration\contracts\v04_draft\test_v04_draft.py
```
المتوقع: 12 tests OK إذا تطابق العقد الفعلي. تأكدي من المسارات والإصدارات. إذا اختلف SHA256 توقفي وأرسلي النسخة الجديدة للمراجعة.
لا commit/push أو تعديل A/C من هذه الحزمة.
