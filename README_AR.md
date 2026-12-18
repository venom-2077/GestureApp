# Gesture App — Final Competition Edition (Windows + Web)

## التحديث النهائي — ابدأ هنا

- افتح BUILD_EXE.bat على Windows 10/11 x64 بعد تثبيت Python 3.12 x64. يثبت المكتبات المطلوبة، يشغل الاختبارات، ويبني ملف dist\GestureApp.exe واحدًا باللوجو المرفق. يعمل اختصارًا على سطح المكتب أيضًا. بعد نجاح البناء لا تحتاج VS Code أو Python مثبتًا لتشغيل الـ EXE نفسه. لم يتم إنتاج أو تشغيل ملف Windows EXE داخل بيئة Linux الحالية.
- اللوجو داخل الواجهة، في نافذة البرنامج، وفي أيقونة EXE واختصار سطح المكتب وأيقونة Web/PWA.
- بعد START CAMERA ثم ENABLE افتح كفك مرة ثم ابدأ التحكم. فتح الكف بعد الخروج من Zoom/Scroll يعيد تفعيل النقر لتجنب كليك عشوائي.
- Scroll أكثر استجابة، مع تجاهل الاهتزازات البسيطة. Zoom يعمل بالإيدين حتى لو اخترت Left أو Right من الإعدادات، ويوقف تكرار الزوم عند ثبات الإيدين. Zoom يرسل Ctrl + أو Ctrl - وقد يختلف حسب البرنامج المفتوح.
- شاشة DEMO بها اختبار النقر بأنواعه ومنطقة للـ Scroll وZoom. في الرسم يتم فصل الخط عند فقدان اليد. الأمان ESC يوقف الحركة والصوت كذلك.
- نسخة الويب تم تحديثها بإشارات التمرير والتكبير والتصغير على Scroll & Zoom Lab، وإشارات Right/Double click على بطاقات الاختبار. لا تتحكم في Windows أو علامات تبويب أخرى.
- صوت Offline English اختياري: شغّل install.bat ثم INSTALL_OFFLINE_VOICE.bat. نزّل نموذج Vosk إنجليزي من الجهة الرسمية، وفكّه داخل models/vosk-en بحيث يحتوي مباشرة على am وconf. أعد بناء EXE إذا كنت ستستخدمه، وضع النموذج بجوار الـ EXE في dist/models/vosk-en أو %APPDATA%/GestureFlowPro/models/vosk-en. اختر offline-en من Advanced Settings ثم Voice ON. النموذج غير مرفق؛ لم يتم اختبار ميكروفون أو نموذج حقيقي هنا. العربية والإنجليزية Online كما في الإصدار السابق.
- الاختبارات: 48 Python و7 JavaScript ناجحة آليًا، بدون كاميرا. جودة الأداء الواقعي تحتاج جهاز المسابقة، ولا توجد قياسات FPS فعلية من هذه البيئة.

الشرح التالي يحتفظ بتفاصيل الإصدارات السابقة؛ تعليمات بناء الملف النهائي أعلاه هي المعتمدة.

نسخة مطوّرة من ملفاتك `gestureflow_easy.py`, `gesture_logic.py`, `drawing_board.py`، مع ملفات إضافية حقيقية للتعامل مع الإعدادات وأوامر ويندوز. **لا تحتاج فتح VS Code في كل تشغيل.**

## التشغيل (Windows 10/11 — 64-bit)

1. فك ضغط الـ ZIP بالكامل في فولدر جديد، **ما تشغّلش البرنامج من داخل ملف ZIP**.
2. ثبّت **Python 3.12 x64** من python.org (وفعّل Python Launcher)، إن لم يكن مثبتًا بالفعل.
3. افتح `install.bat` مرة واحدة؛ سيثبّت المكتبات الأساسية ويشغّل كل الاختبارات.
4. افتح `START.bat` لتشغيل البرنامج. اختياري: `CREATE_DESKTOP_SHORTCUT.bat` يعمل أيقونة على سطح المكتب.
5. من الواجهة اضغط **START CAMERA** ثم **ENABLE**. جرّب زر **TEST CLICK**، وبعدها **OPEN AIR DRAWING BOARD**.
6. اختبر أول مرة داخل تطبيق غير مهم؛ التحكم الحقيقي في الماوس ولوحة المفاتيح قد يضغط على أي تطبيق ظاهر.

### الإضافات في هذه النسخة

| الخاصية | الحالة | مكانها |
|---|---|---|
| Left / Right / Double / Triple Click وDrag | موجودة من Phase 1 | Mouse |
| Scroll رأسي/أفقي وZoom وPrecision وFreeze وDwell | موجودة | Mouse |
| توقف طوارئ ESC وPyAutoGUI failsafe | موجود | كل الأوضاع |
| رسم Air Pen مستقل عن Windows drag | موجود من Phase 2 | AIR DRAW |
| ألوان، أدوات، استيكة، أشكال، Undo/Redo، PNG/PDF، `.gflow` | موجود | AIR DRAW |
| استيكة **حقيقية للـ strokes** بدل الرسم بالأبيض | **جديد** | AIR DRAW → Eraser (يمسح الخط الملامس بالكامل) |
| تقليل وصلات التتبع الطويلة | **جديد** | AIR DRAW تلقائيًا |
| Smart Shapes هندسي (line, ellipse, rectangle) | **جديد؛ تجريبي** | AIR DRAW → SMART SHAPES |
| معرض للرسومات PNG + editable `.gflow` | **جديد** | AIR DRAW → SAVE TO GALLERY / OPEN GALLERY |
| Automatic Pinch Calibration (فتح/ضم صباعين) | **جديد** | ADVANCED SETTINGS → CALIBRATE |
| اختيار اليد Left/Right/Any | **جديد** | ADVANCED SETTINGS |
| حفظ الإعدادات وNamed Profiles | **جديد** | ADVANCED SETTINGS؛ يحفظ في `%APPDATA%\GestureFlowPro` |
| Custom gesture mapping + تدريب وقفة يد مخصصة | **جديد؛ static pose matching** | ADVANCED SETTINGS → mappings/training |
| Live Tutorial + FPS + pinch ratio + hand-label confidence | **جديد** | TUTORIAL وداخل الكاميرا |
| اختيار Middle finger pen-lift أو إلغاؤه | **جديد** | ADVANCED SETTINGS (مغلق افتراضيًا لتسهيل الكتابة) |
| Windows system actions + Screenshot / Clipboard / OSK | **جديد** | CONTROL CENTER |
| PowerPoint navigation / Zoom | **جديد** | CONTROL CENTER → Presentations |
| Media keys / Volume / Play/Pause | **جديد** | CONTROL CENTER → Media |
| Brightness | **اختياري** | requires `screen-brightness-control`, hardware support |
| Voice commands (ON/OFF switch) | **اختياري** | VOICE: ON للاستماع المستمر للأوامر؛ VOICE: OFF لإيقاف الميكروفون؛ يتطلب SpeechRecognition وPyAudio والإنترنت |
| OCR (English, Tesseract) | **اختياري/تجريبي** | AIR DRAW → HANDWRITING OCR |
| Windows EXE builder | **موجود كملف بناء، وليس EXE جاهزًا** | BUILD_EXE.bat (يعمل على Windows) |
| Browser demo | **مرفق كنسخة منفصلة** | `web/gesture_control_web/index.html`؛ تحتاج HTTPS للنشر |

## استخدام الماوس

- السبابة = تحريك المؤشر.
- Thumb + index pinch سريعة ثم فتح = LEFT CLICK؛ كرّر مرتين / ثلاثًا في نفس المكان = Double/Triple.
- Thumb + index pinch لمدة ~0.5 ثانية + حركة = Drag؛ عند الفتح = Drop.
- Thumb + middle pinch ثم فتح = Right Click.
- أربعة أصابع مطوية + الإبهام لأعلى/أسفل = Scroll؛ إيدان معًا = Zoom.
- أوقف التحكم فورًا بزر **ESC** (حتى لو البرنامج ليس في المقدمة على Windows) أو حرّك المؤشر بالماوس الحقيقي إلى أعلى اليسار.

## استخدام Air Drawing (الأهم)

1. اختار **OPEN AIR DRAWING BOARD**.
2. اعمل Pinch واحدة بين الإبهام والسبابة لتشغيل القلم (PEN ON)، ثم **افتح الصباعين**.
3. حرّك السبابة بحرية للرسم. في وضع الرسم **لا تحتاج الاستمرار في ضم الأصابع**.
4. اعمل Pinch تانية لإيقاف القلم؛ يمكنك التحرك لبداية حرف جديد بدون خط واصل.
5. لو عايز ترفع القلم سريعًا من غير Pinch، فعّل **Middle-finger pen lift** من ADVANCED SETTINGS (اختياري؛ افتراضيًا OFF لتجنب توقف الكتابة بالخطأ).
6. لو البرنامج فقد اليد، ينهي الخط الحالي حفاظًا على عدم ظهور خط قافز حين تعود اليد.

**مهم:** استيكة `Eraser` دلوقتي بتحذف stroke كاملًا عند لمسه، وليست قصًّا جزئيًا من منتصف الـ stroke. Smart Shapes ميزة هندسية بسيطة وليست نموذج AI للتعرّف الكامل.

## معايرة الحركة وتجربة المميزات الجديدة

- افتح الكاميرا، بعدين `ADVANCED SETTINGS → CALIBRATE`. اتبع التعليمات: فتح السبابة والإبهام لمدة 3 ثوان ثم ضمهم 3 ثوانٍ. البرنامج يضبط حساسية Pinch بناءً على عيناتك، وممكن تعيد المعايرة وقت الحاجة.
- لتخصيص الاختصارات: `ADVANCED SETTINGS → CONFIGURE GESTURE SHORTCUTS`. الوضع **OFF افتراضيًا للأمان**. فعّل خيار shortcuts بعد حفظ الربط. إشارة ثابتة لمدة نحو ثانية تشغّل الاختصار المحدد، وليس أثناء الكليك أو السحب.
- لتدريب **وضعية ثابتة**: `TRAIN A CUSTOM STATIC GESTURE`، واسم/أمر، ثم التقط 3 عينات من نفس الوضعية بالكاميرا. هذا **exemplar matching** وليس تدريب نموذج ML على حركة زمنية كاملة؛ يتطلب تمييزًا بصريًا واضحًا عن وضعيات الماوس.
- `ADVANCED SETTINGS` فيه حفظ وفتح Profiles بأسماء مختلفة. الإعدادات محفوظة حتى بعد إغلاق البرنامج.
- `CONTROL CENTER` فيه أزرار Windows حقيقية: لقطة شاشة، نسخ ولصق، OSK الحقيقي، تنقل سلايدز، صوت وميديا. **Windows Keyboard** يشغّل لوحة مفاتيح Windows الرسمية، بخلاف `VIRTUAL KEYBOARD` الداخلية التي تكتب في نافذتها وتتيح نسخ النص.

## الميزات الاختيارية

لتثبيت مكتبات المميزات الاختيارية: `INSTALL_OPTIONAL_AI.bat`. قد يحتاج PyAudio تجهيزًا مستقلًا؛ صوت Google recognition يحتاج إنترنت. تحتاج OCR تثبيت **Tesseract OCR for Windows** خارجيًا وضمه للـ PATH؛ `pytesseract` وحده غير كافٍ. قراءة الكتابة اليدوية غير مضمونة، خصوصًا الخط المتصل أو الكتابة في الهواء.

**برنامج مستقل EXE:** شغّل `BUILD_EXE.bat` على Windows ثم افتح `dist/GestureApp.exe`. لا يحتوي الـ ZIP على EXE مُجمّع مسبقًا، ويحتاج البناء والاختبار على Windows.

**نسخة الويب:** داخل `web/gesture_control_web`، وهي Demo مطوّرة تتضمن Scroll & Zoom Lab وRight/Double Click على بطاقات الاختبار. لا تتحكم في Windows خارج الصفحة؛ للنشر ارفع المجلد الذي يحتوي على `index.html` إلى استضافة HTTPS.

## اختبارات الجودة

```bat
.venv\Scripts\python.exe -m unittest -v test_gesture_logic.py test_features.py
```

اختبارات المنطق: الكليك والسحب والرسم والإعدادات والـ profiles والتعرّف الهندسي ومطابقة وضعية اليد، لا تحتاج كاميرا. يوجد كذلك `smoke_ui_no_camera.py` لاختبار واجهة تطوير داخل Xvfb (Linux)، ليس مطلوبًا على Windows. **لم يتم اختبار أداء الكاميرا أو التحكم الحقيقي في Windows في بيئة المستخدم**، لذلك لا يمكن ضمان خلوها من الأعطال أو جودة السلاسة قبل تجربة الجهاز فعليًا.

### أخطاء شائعة

- `No module named mediapipe`: شغّل `install.bat` من جديد باستخدام Python 3.12 x64.
- `Could not open camera`: اقفل Zoom/Camera/Teams وتحقق من Camera Privacy Settings، وجرّب كاميرا `camera_index = 1` إذا عندك كاميرتان.
- ما فيش Click: جرّب `CALIBRATE`، ثبّت إيدك، وقارن Pinch ratio في واجهة الكاميرا بالحد المضبوط.
- الخطوط بتتقطع: قلل الاهتزاز والإضاءة الخلفية، اقفل خيار Middle-finger pen lift، وجرب Pinch ON/OFF منفصلة بدل الإمساك المستمر.
- Settings لا تُحفَظ: تحقق من صلاحيات الكتابة على `%APPDATA%\GestureFlowPro`.
- `BUILD_EXE` أخفق: ابعتلي نص رسالة الخطأ بالضبط؛ بناء حزمة MediaPipe مع PyInstaller قد يحتاج تعديل hook أو إصدار.

### هيكل الملفات

- `gestureflow_easy.py`: الواجهة، MediaPipe، حركة المؤشر واليد.
- `gesture_logic.py`: click/drag/pinch/OneEuro primitives من النسخة الأصلية.
- `drawing_board.py`: استوديو الرسم، الاستيكة الحقيقية، المعرض وOCR اختياري.
- `feature_modules.py`: الإعدادات، التعرف الهندسي، المعايرة، وضعيات اليد.
- `ui_extensions.py`: Advanced Settings، Profiles، Calibration، Tutorial، Pose Training، Control Center.
- `system_actions.py`: أوامر Windows والوسائط والصوت بشكل صريح ومقيّد.
- `test_gesture_logic.py` + `test_features.py`: اختبارات منطق دون كاميرا.
- `install.bat`, `START.bat`, `CREATE_DESKTOP_SHORTCUT.bat`, `BUILD_EXE.bat`, `INSTALL_OPTIONAL_AI.bat`.
- `web/gesture_control_web`: عرض ويب منفصل.

**النطاق غير المكتمل:** نموذج Deep Learning لتعلم حركات زمنية جديدة بالكامل؛ OCR موثوق للخطوط اليدوية المعقدة؛ نسخة Web مساوية للتحكم المكتبي؛ وتجربة كاميرا فعلية على جهازك. هذه تحديات مستقلة وليست وظائف أزعم أنها تمت تلقائيًا.

**الخصوصية:** فيديو الكاميرا في نسخة Windows يُعالَج محليًا ولا يُرفع تلقائيًا. لكن ميزة `VOICE: ON` الاختيارية تستخدم Google Speech Recognition عبر الإنترنت لكل عبارة صوتية يتم التقاطها أثناء التشغيل، ولذلك لا تستخدمها لمعلومات حساسة. لإيقاف الاستماع اضغط `VOICE: OFF`، وستُغلق جلسة الميكروفون بعد انتهاء أي تسجيل قصير جارٍ. لا يبدأ الاستماع تلقائيًا عند تشغيل البرنامج.


## Voice Fix v3 — Temporary Redirect

تم تعديل `system_actions.py` ليستخدم HTTPS عند التعرف الصوتي بدل عنوان HTTP الافتراضي الذي قد ينتج عنه Temporary Redirect. شغّل `FIX_VOICE_DEPENDENCIES.bat` بعد `install.bat`، ثم افتح `START.bat`. يجب توفير اتصال بالإنترنت؛ الخدمة التجريبية من Google ليست مضمونة الاستمرارية.


## v4 — Mouse / Zoom / Scroll Optimization (التحديث السابق)

الملفات المطوّرة: `gestureflow_easy.py` و`gesture_logic.py` و`feature_modules.py`.
تم الحفاظ على Drawing وVoice Fix v3 وبقية المزايا الموجودة. تفاصيل v4 التالية تاريخية؛ النسخة النهائية تضيف التحسينات المذكورة في بداية الملف للـ Windows والويب.

### الاختصارات الأسهل

| الإشارة | الوظيفة |
|---|---|
| الإبهام + السبابة (Pinch ثم افتح) | Left Click |
| الإبهام + الوسطى (Pinch ثم افتح) | Right Click |
| الإبهام + البنصر (Pinch ثم افتح) | Double Click مخصص؛ ينفّذ كليكتين |
| ضم الإبهام + السبابة مرتين سريعًا في نفس المكان | Double Click بالطريقة القديمة، ما زالت موجودة |
| ضم الإبهام + السبابة باستمرار ~0.5 ثانية | Drag، افتح الصباعين للـ Drop |
| **ارفع السبابة والوسطى فقط، ثم حرّك الإيد رأسيًا** | Scroll Up/Down؛ وقف تحريك الإيد لتتوقف الصفحة |
| إقفال 4 أصابع، ورفع/خفض الإبهام | بديل Scroll القديم مع تهدئة وتأكيد أطول |
| **إيدين، سبابة واحدة مرفوعة في كل إيد**، ثم قرب/بعد | Zoom Out / Zoom In مع منع التشغيل العشوائي |

### الإعدادات الجديدة

- `Zoom distance per step`: **0.055 افتراضيًا**، قلل الرقم لو عايز Zoom أسرع، وزوده لو Zoom حساس بزيادة.
- `Two-finger scroll`: شغال افتراضيًا؛ تقدر تقفله من Extra Pointer Features.
- `Scroll speed`: جرب 2 أو 3 في البداية. التمرير بإصبعين يعتمد على حركة الإيد (مش مؤقت بيكرر Scroll حتى لو إيدك ثابتة).
- لو فعّلت إعداد `Peace sign` كاختصار مخصص، **Two-finger scroll له أولوية**؛ اقفل Two-finger scroll لو عايز تستخدم الإشارة كاختصار.
- اضغط **MOUSE GESTURE TEST** من الشريط الجانبي لاختبار Right Click وDouble Click على Windows وتسجيل العدد.
- إلغاء Zoom عشوائيًا: وجود إيدين فقط لم يعد كافيًا؛ لازم وضعية السبابة مرفوعة في كل إيد وثبات بسيط في البداية.
- تم تخفيف معالجة معاينة الكاميرا إلى نحو 12–15 إطار عرض/ثانية حسب الأداء، مع بقاء معالجة تتبع الإيد مستقلة؛ ده ممكن يقلل استهلاك المعالج، لكنه ليس ضمانًا لزيادة FPS على كل الأجهزة.

### اختبار آلي كامل دون كاميرا

```bat
RUN_TESTS.bat
```

أو:

```bat
.venv\Scripts\python.exe -m unittest -v test_gesture_logic.py test_optimization.py test_features.py test_voice_fix.py test_voice_toggle.py
```

**مهم:** الاختبارات الآلية لا تثبت إن الحركات سلسة على كاميرا جهازك، فاختبر فعليًا داخل نافذة MOUSE GESTURE TEST ومتصفح آمن، وبعدين عدّل الإعدادات. `ESC` للإيقاف الفوري.


## Voice toggle — continuous commands (2026-11)

- **VOICE: OFF** عند فتح البرنامج: الميكروفون غير مستخدم بواسطة الميزة.
- اضغط **VOICE: OFF** مرة لتشغيله؛ يتحول إلى **VOICE: ON**. تحدث بالأوامر الموجودة مثل `volume up`, `next slide`, `screenshot`, أو `ارفع الصوت`؛ سينفذ الأمر ويستمر بالاستماع للأوامر التالية دون ضغطة أخرى.
- اضغط **VOICE: ON** لإيقافه؛ الأوامر التي لم تُنفذ بعد يتم تجاهلها فورًا، ويتوقف تسجيل الصوت عند أول فرصة أثناء قراءة الميكروفون، ثم يُغلق المصدر. لو طلب التعرف عبر الإنترنت جارٍ فقد يتأخر تحرير الجهاز لحين انتهاء الطلب، ولكن لن تُنفَّذ أوامر بعد OFF.
- يعمل هذا الزر في تطبيق Windows/Tkinter، وليس صفحة `web/` التجريبية. لا يبدأ التعرف على الصوت تلقائيًا عند فتح البرنامج. يتطلب الإنترنت ويستخدم خدمة Google التجريبية للتعرف على الكلام. اختيار `en-US` أو `ar-EG` من Advanced Settings يُطبق عند تشغيل الصوت من جديد.
- حالة الميكروفون تظهر تحت شريط الأزرار. ويمكن إيقافه أثناء تشغيل الكاميرا أو بدون كاميرا. **مهم:** أثناء وضع ON يتم إرسال العبارات الملتقطة لخدمة Google للتعرف عليها ثم مطابقتها بالأوامر؛ لا يوجد Wake-Word محلي يعمل دون إرسال الصوت.
