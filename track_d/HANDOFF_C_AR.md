> **تحديث حزمة التصحيح:** هذا المستند يحفظ وصف الربط السابق بـ RuntimeDriver.
> عند استخدام فرع C event-driven-brain، لا تُنشئ D مشغّلًا أو Host آخر.
> الربط المقترح والمختبر برمجيًا هو `bind_event_host(host, slots=...)`؛
> راجعي `RECOVERY_STAGE1_AR.md`. يلزم تأكيد تكامل الـrunner الأصلي من C/A.

# تسليم مسار D إلى C — 24 ديسمبر 2026

## الموجود

- `live_app_server.py` ينشئ جلسة `gemini-live-1` أو `gemini-live-duplex-1` حسب اختيار المستخدم ويعطي المتصفح رمزًا مؤقتًا.
- `live_ui/app.js` يرسل المايك بعد موافقة المتصفح، ويستقبل اقتراح
  `propose_user_intent` من Gemini.
- `live_ui/privacy_gate.js` يلتقط نافذة مختارة ويعرضها محليًا، ثم يتطلب
  موافقة مستقلة قبل إرسال بث Canvas إلى Gemini. يوقف الالتقاط ويحوّل البث
  إلى الأسود عند الإلغاء. **لا يكشف البيانات الحساسة داخل النافذة تلقائيًا**؛
  يستخدم في العرض نافذة ببيانات مصطنعة فقط.
- يبلّغ `/input_started` عن بداية الكلام محليًا،
  وتوجد أيضًا أداة يدوية «سأتكلم الآن» عند اتصال Shared Host.
- D يتحقق من الاقتراح ويُنتج `IntentUpdate` v0.3. في الربط الحقيقي يحفظ
  `TaskSlots` النتيجة فقط بعد قبول C؛ وضع العرض المحلي يثبتها في fixture مستقل.
- يُرسل اقتراح Gemini فورًا دون انتظار النص النهائي؛ انتظار النص كان يوقف
  المحادثة الحية. إذا اقترح `modify` بالاسم الحالي نفسه ولم يظهر اسم صريح
  في نص المستخدم المتاح، يرفض D التعديل ويطلب الاسم الجديد. النص المتاح
  يُستعمل مؤقتًا في D ولا يُرسل إلى C أو يُحفظ في ملف.
- التجربة الحية على `gemini-live-1` أظهرت رسائل `new → modify → cancel`
  لإنشاء مجلد مفضلة. الرسائل المعروضة تحمل مراجع `slot`؛ مراجعة القيم الحرفية
  داخل `TaskSlots` مطلوبة عند الربط. بعد `cancel`
  تُغلق المهمة ويُرفض أي تعديل لاحق لها.
- هذه واجهة لمهمة `bookmarks.create_folder` فقط، ولا يوجد تنفيذ Windows فيها.
- `live_bridge.py` يحتوي `RuntimeDriverPort` الذي يربط أحداث D بواجهات
  `RuntimeDriver.begin_input` و`submit_intent` و`stop`، ويرسل قرار الموافقة
  إلى `WireSession.approve` الموجود فعلًا في C. اختُبر الربط بعقدة C بديلة؛
  لم يُشغّل بعد مع `RuntimeDriver` الحقيقي أو منفّذ A.
- `approval.py` يبني `ApprovalDecision` من هوية Action عند موافقة أو رفض
  صريحين، و`LiveBridge.user_approval` يرسلها إلى `c_port.submit_approval`.
  عرض Action وزري الموافقة والرفض ينتظران نقطة إرسال Action من Shared Host.

## المطلوب للربط

1. Shared Host يمرر factory إلى `bind_shared_host(factory)`؛ يعيد factory
   كائن `LiveBridge(RuntimeDriverPort(driver), session_id=..., task_id=...)`
   بمعرّفات v0.3 الحقيقية من `WireSession` في C. لا تستخدم معرّفات جلسة
   Gemini بوصفها معرّفات العقد. ينشئ C الـdriver والـsession ويملك دورة
   حياتهما؛ D لا ينشئهما من رسائل المودل.
2. `/input_started` يستدعي `bridge.input_started()` ثم
   `driver.begin_input()` قبل انتظار قرار Gemini. كاشف بداية الصوت في
   المتصفح تجريبي؛ زر «سأتكلم الآن» يتيح بدءًا صريحًا قبل الكلام.
3. `/intent` يستدعي `bridge.submit_proposal(...)`؛ يبني `IntentUpdate`
   ويستدعي `driver.submit_intent(message, input_epoch=epoch)` عبر c_port.
   لا يثبت الـSlots أو Revision في D إلا إذا قبل C الرسالة.
4. `TaskSlots` في D هو مالك القيم الحرفية. C يستلم مراجع `slot` فقط؛ يجب
   الاتفاق على آلية طلب القيمة عند التنفيذ مع التحقق من `session_id` و`task_id`
   وصلاحية المرجع. المرجع القديم يسقط بعد `modify`، وكل المراجع تسقط بعد
   `cancel`.
5. زر «وقف» يستدعي `bridge.stop_button()` مباشرة ثم يوقف جلسة Gemini.
   Shared Host يربطه بـ`driver.stop()` وإلغاء A حسب هوية الفعل.
6. يمرر C الـAction المعلّق إلى D لعرضه على المستخدم؛ من ضغط موافقة/رفض
   صريح يستدعي Shared Host `bridge.user_approval(...)`. يمر القرار عبر
   `RuntimeDriverPort.submit_approval` إلى `WireSession.approve`، وليس إلى
   دالة غير موجودة في `RuntimeDriver`. موافقة المايك ليست موافقة تنفيذ.

## معيار قبول الربط

أمر سعودي بإنشاء مجلد `دراستي_4250`، ثم تعديل الاسم إلى `مصادري_4250`، ثم
إلغاء في تشغيل مستقل. يُرفض الإجراء القديم، ولا يُعلن النجاح إلا بعد
`ActionResult` وملاحظة فعلية جديدة من A. قبل ذلك تعرض D «تم تسجيل الطلب
للتخطيط» فقط.
