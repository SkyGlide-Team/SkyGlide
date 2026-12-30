# Track D — حزمة التصحيح الأولى (25 ديسمبر 2026)

## حدود الحزمة
- مخصصة للنسخة المحلية المرفقة `SkyGlide.zip`، فرع D عند `11ba24f` مع تعديلاته غير الـcommitted؛ لم تُعدّل فروع A/B/C، ولم يتم commit/push/merge.
- راجعنا مراجع Git الفعلية في الأرشيف: main `f5154ed`؛ A `6062472`؛ B integration `63d5b00` وresearch `c4bf1a2`؛ C intelligence `6c54f2c`، acceptance `048f434`، event-driven `e10b302`؛ docs `6605bfa`. لم نستطع تحديث المراجع من GitHub بسبب تعذّر الوصول/SSL؛ commit `9933de9` المذكور في تقرير STOP غير موجود في الأرشيف.
- مرجع Handbook: صفحة 24 (الموافقة وهوية الإجراء وSTOP بعد الالتزام)، 25 (العقود ورفض غياب الأدلة)، 26 (قناة STOP المحلية والتفريغ الموثوق؛ الصوت اختيار إضافي)، 29–31 (D والخصوصية)، 39–46 (التقييم)، 60–65 (المخرجات والتكامل). لا تغيّر حزمة D الـwire schema 0.3.
- الاستخدام على نسخة آمنة أولًا. لا تُرسلها باعتبارها تسليم 100%.

## ما تغير
| ملف | التغيير |
|---|---|
| intent_bridge.py | قفل الوصول إلى المراجع، فصل نسخة الرسالة من الحالة الداخلية، وإلغاء أي commit متأخر بعد STOP. |
| live_bridge.py | EventHostPort يستخدم نفس EventHost؛ رفض input epoch غير موجود/متأخر، والحفاظ على RuntimeDriverPort القديم لاختبار الرجوع. |
| local_control.py | قراءة HostView؛ STOP يستدعي EventHost.stop مباشرة، ويحفظ نتيجة بوابة التنفيذ والـreconciliation ودليل الحالة قبل الإيقاف؛ الموافقة على هوية الإجراء الحالي فقط. |
| live_app_server.py | منفذ 8766 مستقل للـHost الفعلي بعد bind_event_host؛ حماية origin/token؛ العرض التجريبي على 8765 بلا صلاحية Host؛ منع ربط SDK خارجي بسلطة التنفيذ. bind_shared_host القديم يرفض الربط غير الآمن صراحة. |
| live_ui/control.* | واجهة محلية عربية تعرض الإجراء الفعلي وزر موافقة/رفض وSTOP، بلا Google SDK. |
| live_ui/app.js, index.html | إبقاء العرض السابق مع تحميل SDK بعد الموافقة، الفصل بين انتهاء الصوت ونجاح STOP، ضبط أجيال النص؛ التحقق من النص والاسم قبل عرض الاقتراح. |
| evaluation/track_d/validate_independent_dataset.py | تدقيق مستقل للـCSV بعد الاتفاق، ولا ينشئ الأوامر أو يخترع معرّفات. |
| tests/track_d/check_event_host_control.py, test_recovery_boundaries.py | اختبارات الحد الفاصل وHTTP مع كود C الحقيقي وبيئة الاختبار البرمجية الموجودة لدى الفريق. |

## تركيب الحزمة على جهازك
استخرجي الحزمة في مجلد خارج مشروعك. أنشئي نسخة من مجلد SkyGlide المحلي للاختبار.
من PowerShell داخل مجلد الحزمة:
```powershell
python .\apply_recovery.py --repo "C:\مسار\نسخة-SkyGlide"
python .\apply_recovery.py --repo "C:\مسار\نسخة-SkyGlide" --apply
```
الأمر الأول تحقق جاف فقط، والثاني يكتب الملفات المطابقة للـSHA256 ويحفظ النسخ السابقة في مجلد Backup خارجي. إذا ظهر اختلاف STOP: لا تستبدلي الملفات؛ اعرضي الاختلاف. لا يكتب Git ولا يستبدل ملفات زميل. ملف recovery.diff يبيّن التغييرات الإضافية فوق ملفات المستخدم قبل بدء العمل وليس كل تغييرات Git غير المرفوعة.

## اختبار D مباشرة
داخل نسخة SkyGlide:
```powershell
python -m unittest discover -s tests/track_d -p "test_*.py" -v
node --test tests/track_d/test_privacy_gate.mjs
```
المتوقع: 23 Python ناجحة، اختبار JS واحد. نسخة العرض الصوتي كما كانت: `python -m track_d.run_live_app` (تحتاج المفتاح عند الاتصال؛ لا تضعينه في Git).
لا تُشغلي العرض الصوتي لتقييم STOP الفعلي.

## اختبار التكامل البرمجي المتاح
يلزم checkout مستقل لـ C يحتوي `intelligence/event_host.py` و`tests/track_c`، عند `e10b302` للمقارنة الدقيقة؛ لا تدمجي الفرع.
```powershell
python tests/track_d/check_c_handoff.py --c-root "C:\مسار\C"
python tests/track_d/check_event_host_control.py --c-root "C:\مسار\C"
```
الأول 3 فحوص، والثاني حالتان بالـHTTP على نفس EventHost الحقيقي، باستخدام fixture C/A البرمجية الأصلية الموجودة في الفرع وليس A native. لإجراء نفس الاختبار من زر متصفح فعلي اختياريًا (بعد تثبيت playwright في بيئة الاختبار فقط):
```powershell
python tests/track_d/check_event_host_control.py --c-root "C:\مسار\C" --chromium "C:\Program Files\Google\Chrome\Application\chrome.exe"
```
لم يُنفّذ خيار Chromium هنا لأن البرنامج الثنائي للمتصفح غير متاح، وليس لدينا إثبات نقرة browser أو Windows. عند الاختبار سيرفض C أي موافقة قديمة، وقبل الحفظ 0 artifacts، وبعد الحفظ 1 artifact. هذه ليست بيانات Windows.

## الربط الفعلي مع زميلي C/A (يتم من الـrunner المشترك)
في مكان إنشاء EventHost الفعلي ومخزن D TaskSlots نفسه، قبل تشغيل خادم التحكم وعلى نفس عملية Python: استدعاء `track_d.live_app_server.bind_event_host(host, slots=slots)`؛ ثم `main()` لخدمة HTTP المحلية (يمكن تشغيلها في thread مخصص للخدمة بواسطة مالك الـrunner). الاسمان host وslots يرمزان للكائنين اللذين يملكهما أصلًا الـrunner؛ لا تنشئي EventHost أو RuntimeDriver جديدًا ولا تعيدي tick. يجب أن تكون نفس slots المستخدمة في تحقق C وحل A. لا تكفي نسختا Python منفصلتان؛ الكائن نفسه ضروري.
افتحي `http://127.0.0.1:8766/control` بعد الربط. الواجهة ترفض الحالة غير المتصلة، ولا تستعمل Google.
C الحالي يزيد intent_revision وplan_revision وinput_epoch مرة لدى emergency_stop. لا تعرض D «تم الحفظ قبل الإيقاف» إلا إذا كان نفس task في succeeded مثبت قبل STOP، ثم cancelled مع زيادة المراجعات المتوقعة، بلا reconciliation/fault. لا تعد حالة cancelled دليل تراجع. عند الأثر غير المحسوم تعرض D نتيجة غير مؤكدة. التحقق النهائي من المجلد المستقل يتطلب A.
- A/C: مرّرا الـHost في نفس عملية الـrunner، ثبّتا نسخة C المطابقة `9933de9`، واتفقا على ربط مخزن D والـatomic acceptance قبل worker dispatch (الـworker قد يبدأ بعد submit_intent وقبل commit للـslots). لا تُستخدم القناة الصوتية الحالية كمدخل موثوق لـC إلى أن تتوفر local ASR أو نص محلي متفق عليه.
- اختبار native: حالة STOP قبل Save من زر التحكم المحلي، ثم حالة منفصلة بعد Save المؤكد من نفس الزر؛ تحققي من المجلدات من A قبل/بعد وعدد Save، receipt وgate_closed، الحالة/المراجعات، صلاحية الموافقة. لا تمنحي زرًا لمهمة مختلفة؛ لا يُعد إغلاق الصوت إيقاف تنفيذ.

## Dataset
لا يوجد CSV مئة أمر جديد في الحزمة. B kit v0.4 يحتوي 3 IDs مرجعية فقط، لا 5 مهارات معتمدة للتنفيذ؛ B research فيه candidate غير مصرح للتنفيذ. لا نعدّ قائمة intents من C مكتبة skills.
بعد قبول B/C لمعرّفات المهارات الخمس ووسوم اللغة/نوع النية وunknown representation، استخدمي المدقق. ملف agreement JSON يجب أن يضم: `catalog_skill_ids` (كل المعرفات الفعلية)، `evaluation_skill_ids` (خمسة منها)، `unknown_expected_skill` (النص المتفق عليه؛ قد يكون فارغًا إذا الفريق اعتمده)، `language_labels` (mapping المجموعات saudi/msa/english/mixed إلى رموزها المعتمدة)، `known_intent_types` و`unknown_intent_types`، `catalog_revision` و`agreement_reference`. هذه حقول المدقق المحلي وليست عقدًا جديدًا مع B/C.
المدقق يستلزم CSV النهائي وأي مصادر تطوير/اختبار سابقة من B/C وD. تقاطع النصوص المطبع والـnear duplicates ليس ضمانًا مع corpora مفقودة أو بديلًا عن التحكيم الدلالي. لا تُعرض نتائج تقرير validation قبل تجهيز البيانات الحقيقية.

## سجل الاعتماديات
| الناقص | المسؤول | الحالة | السبب والمطلوب | يمنع |
|---|---|---|---|---|
| commit C 9933de9 + native runner + إنشاء EventHost | C مع A | Missing/Blocked | توفير الكود/commit الفعلي وموقع إنشاء host/slots وربط D؛ الاطلاع على التغييرات بعد e10b302 | الاختبار النهائي |
| الربط الذري للـslot commit والـworker | C مع A وD | Unverified/Blocked | تأكيد كيفية إتاحة القيمة المعتمدة قبل dispatch دون كشف pending غير معتمد | المدخل النصي الفعلي الجديد |
| A native runtime / evidence / grant | A | Unverified | Windows runner الحقيقي، نتائج قبل/بعد وعدد Save، حالة reconciliation، وقف المصدر عند سحب الإذن | إثبات الحفظ والحالة الفعلية |
| 5 IDs معتمدة + مراجعة الإصدارات والـlabels + corpora | B مع C | Incomplete/Blocked | ملف catalog فعلي وتأكيد المهارات والوسوم وتمثيل unknown وملفات بيانات الاختبارات | إنشاء الـ100 أمر |
| Masking وlocal ASR | D مع A source | Partial | لا توجد اختبارات حجب بيانات حساسة داخل نافذة فعلية أو اختبار صوت موثوق، لا نستخدم بيانات شخصية | جزء الخصوصية والصوت |
| GitHub latest | جميع المسارات | Unverified | تحديث/نسخة archive بآخر مراجع الفروع ومقارنة diff | إثبات التوافق مع أحدث الفروع |

## التقدم
الاختبارات البرمجية في هذه الحزمة ناجحة: 23 Python + 1 JS + 3 handoff + 2 EventHost HTTP + 149 C. 
هذه أعداد اختبارات فقط؛ لا يجوز تحويلها إلى نسبة إكمال Track D. 
إغلاق STOP من الزر الحقيقي على جهازك، توثيق A+C native، local ASR/duplex، حجب الشاشة، Dataset الـ100 وتقييمها، توثيق التسليم لا تزال غير مكتملة أو غير متحققة. لا يمكن احتساب نسبة إجمالية رسمية جديدة دون متطلبات موثقة وأوزان معتمدة ونتائج التكامل.
