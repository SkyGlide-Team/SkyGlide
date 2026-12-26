# قبول D الصوتي على Windows

الحزمة مستقلة. تستخدم D عند 54361e6 مع إضافة ملفات الصوت المحلية المراجعة من D، وA عند 24b07ba وC عند a7a6ce6. لم يتغيّر الجسر أو خادم الصوت أو شيفرة الوسائط. استبدلنا فحص مساري Git داخل مشغّل D بفحص جذري المصدر وجميع بصمات الملفات. لا تدمجها مع مجلد Windows السابق. تحتاج Windows 11 وChrome إنجليزيًا وPython 3.11 وNode لاختبارات المتصفح. استخدم جلستك المصرح لها ومفتاح Gemini المحلي فقط، ولا تكتبه في الدردشة أو السجل.

افحص SHA256 مقابل البصمة المرسلة. نفّذ الأوامر التالية من PowerShell وأبقِ المجلدات a وc وd دون تعديلات.

```powershell
$ErrorActionPreference = "Stop"
$zip = "$HOME\Downloads\SkyGlide-Voice.zip"
Get-FileHash $zip -Algorithm SHA256
$work = Join-Path $env:TEMP ("SkyGlide-voice-"+[guid]::NewGuid().ToString("N"))
Expand-Archive $zip $work
Invoke-Item $work
Set-Location $work
py -3.11 -m venv .venv
if ($LASTEXITCODE) {throw "Python 3.11 required"}
$py = "$work\.venv\Scripts\python.exe"
& $py -I -B verify.py
if ($LASTEXITCODE) {throw "Kit changed"}
& $py -m pip install -r c\integration\track_c_review\requirements.txt comtypes==1.5.0 pynput==1.8.2 six==1.17.0 colorama==0.4.6
if ($LASTEXITCODE) {throw "Install failed"}
Set-Location "$work\d"
node --test tests/track_d/test_privacy_gate.mjs tests/track_d/test_startup_cancel.mjs tests/track_d/test_supervised_voice_startup.mjs tests/track_d/test_shared_voice_audio_only.mjs
if ($LASTEXITCODE) {throw "Media checks failed"}
& $py -I -B -X utf8 tests/track_d/check_shared_voice.py --a-root ../a --c-root ../c
if ($LASTEXITCODE) {throw "Rehearsal failed"}
if (!$env:GEMINI_API_KEY) {throw "Local authorized key required"}
$out = New-Item -ItemType Directory "$work\results"
```

شغّل الحالات منفردة. يُفتح ملف Chrome جديد لكل حالة. اكتب TEST وأنشئ إشارة تجريبية واحدة دون مجلدات. افتح chrome://bookmarks/ وحدد Bookmarks bar في المقدمة خلال 40 ثانية. افتح http://127.0.0.1:8766/control في نافذة أخرى عند ظهور العنوان. وافق على إرسال صوت تجريبي فقط إلى Google، ولا تشارك الشاشة. اضغط «سأتكلم الآن» قبل كل دور وانتظر «الدور جاهز». قل «سوي مجلد في المفضلة اسمه مختبر أول». راجع النص واعتمد النية محليًا ثم عُد للنافذة التجريبية خلال ثماني ثوانٍ. لا تضغط Save داخل Chrome.

- correction عند انتظار الموافقة قل بعد تسليح الدور «لا، سمّه مختبر نهائي». اعتمد النية الجديدة ثم الموافقة الجديدة فقط. ارجع للنافذة بعد كل اعتماد. تحقق من succeeded.
- cancel عند انتظار الحفظ سلّح الدور وقل «ألغ المهمة» ثم اعتمد الإلغاء.
- stop-before اضغط STOP المحلي عند انتظار الحفظ.
- stop-after اعتمد الحفظ وعُد فورًا. بعد succeeded اضغط STOP وتحقق من رسالة «تم الحفظ قبل الإيقاف».

بعد انتهاء كل حالة اضغط Ctrl+C مرة في نافذة التشغيل لجمع النتيجة. أغلق الملف التجريبي بعد كتابة التقرير. لا تُعد تنفيذ أي حفظ غير محسوم.

```powershell
function Invoke-SkyGlideVoiceCase([string]$Scenario) {
    $report = "$out\$Scenario.json"
    & $py -I -B -X utf8 tests/track_d/run_shared_voice_windows.py --a-root ../a --c-root ../c --scenario $Scenario --report $report
    if ($LASTEXITCODE) {throw "Inspect report before continuing"}
    $result = Get-Content $report -Raw -Encoding UTF8 | ConvertFrom-Json
    if (!$result.passed -or !$result.disk_verified -or !$result.host_closed_cleanly) {throw "Unverified"}
    $result | Select-Object scenario,passed,save_starts,disk_verified,host_closed_cleanly
}
Invoke-SkyGlideVoiceCase correction
Invoke-SkyGlideVoiceCase cancel
Invoke-SkyGlideVoiceCase stop-before
Invoke-SkyGlideVoiceCase stop-after
if ((Get-ChildItem $out -Filter "*.json").Count -ne 4) {throw "Missing evidence"}
$archive = "$work\SkyGlide-voice-results.zip"
Compress-Archive -Path "$out\*.json" -DestinationPath $archive
Get-FileHash $archive -Algorithm SHA256
Invoke-Item $work
```

أعد التقارير الأربعة فقط بعد مراجعتها. لا مفاتيح أو تسجيلات. التفعيل يدوي قبل الكلام ولا يمثل Duplex. مهارة الإنشاء هنا من تجهيز القبول المراجع في C، ولا تُحسب كتنفيذ مرشح B.
