# استئناف الربط وتشغيله

> ابدأ بمتطلبات [AUTHORITATIVE-CONTENT](AUTHORITATIVE-CONTENT.md): كل المحتوى يظل في LMS، والكتالوج الكامل والربط المبدئي القابل للتعديل قيد التنفيذ. لا تستأنف إنشاء نسخ كاملة للمناهج.

اقرأ [ROADMAP](ROADMAP.md) و[الأدلة الحالية](validation-20261201.json).
المستخدم أجاز التنفيذ والإعدادات والنشر. اتجاه القراءة LMS → Evidrise فقط.
لا جداول LMS ولا حسابات طلبة فيه؛ لا تطلب نفس التفويض مجددًا.

المصدر AWS eu-west-2، `lms-staging-cluster`، كود1245b3c6 وworkflow46719005374 ناجحان.
هناك تحويل تلقائي بين `login-api:32` نهارًا و`night-api:11` ليلًا، وكلاهما يحمل نفس
مراجع إعدادات التصدير الخمسة. صفر مهام login-api ليلًا مقصود، فلا ترفع desired count.
الـnight-api يشارك target groups للـlogin/learner/curriculum. دورته الحالية مستقرة؛
العدد يخضع للـautoscaling الموجود. لا تغيير routing أو حدود scaling أو AWSCURRENT.
تفاصيل تعافي الربط بعد التحويل في [SOURCE-NIGHT](SOURCE-NIGHT-20261201.json).
لا image pin أو تجاوز CI أو نشر نسخة تجاوزها main. لا حاجة لإعادة activation helpers.

Evidrise على `/var/www/lms-demo` في السيرفر المعتمد؛ النشر `bash /root/deploy-learnhub.sh`
بعد نجاح CI لـmain المحدد. الخدمات lmsdemo-gunicorn/celery/celerybeat، migrations الثلاث
مطبقة في قاعدة المشروع المنفصلة. الإصدار المتحقق `457f4017`، [PR 35](https://github.com/aiteamKBC/learn_hub/pull/35)،
وCI 46732397525 ناجح. بوابة نشر Recorded الإضافية تتبع آخر PR مراجَع. فحص الخدمات وقاعدة البيانات وHTTP بعد هذا النشر PASS؛
الإيصال النهائي [PRODUCTION-20261201.json](PRODUCTION-20261201.json).
الإعدادات enabled محليًا وعلى السيرفر، والمزامنة مجدولة. PR 32 حسّن عرض الوسائط؛
PR 33 أوصل مسار الكورس القديم بالحق المحلي المثبت ومنع completion القديم لهذا التسجيل.
لا تطبع .env أو رموز الخدمة أو signed links. الرمز الحالي ينتهي 2026-12-08 الساعة 19:03 Cairo؛
جدده قبلها عبر secret version محدد مع تحديث مراجع login-api وnight-api معًا، والحفاظ على إعدادات الأعمال.

القبول المنشور للمصدر وللاستيراد نجح؛ 4 مواد كلها مخفية، نسختا محتوى، وصفر حقوق لطلبة حقيقيين.
لا تعِد تشغيل first-import helper لمجرد قراءة الحالة؛ يحفظ دليله الأصلي. راقب
LmsConnection.last_success_at/last_error_code وLmsSyncRun.metrics دون snapshot/PII.
أوامر الصيانة: `check_lms_source --configuration`، `--inventory`،
`sync_lms_source --module <source ID>`. لا تنشر مادة أو تمنح حقًا حقيقيًا أثناء الفحص.

47 focused regressions و30 source tests PASS؛ الفحص الشامل 683 اختبارًا ليس أخضر: نفس 73 خطأ
في baseline، وحالات فشل مسار المزامنة الثلاث الجديدة أُصلحت وتحقق كل console routes نجح.
لا تُعد الفحص الشامل أو فحوص 18 PDF أو المنهج الكامل دون تغيير يبرر التكرار.
أي اختبار طالب بمستخدم synthetic محلي فقط، لا shared Neon. harness tools/harness/lms_local.py
يغلق الشبكة؛ opt-in source media يسمح فقط خدمة المصدر مع بقاء حساب الاختبار محليًا.

الفرعان المحليان محفوظان؛ لا switch/reset/clean/stash/worktree ولا نشر wholesale.
اعزل BunnySource* وbunny_collections.py وملفات milestone غير المتعلقة وtmp/logs/output/.env.
Git API ينشر من main نظيف؛ catalog/models.py يُركب من base مع Lms imports فقط.
لا تجمع اختبارات DB متوازية على نفس test database. GitHub/plugin 403 يُعالج عبر gh الموثق.

المتبقي من الخطة: legacy/evidence/tutor review، رحلات البيع الجزئية/token/subscription،
إكمال الشهادات للمحتوى المستورد، حقوق Live/Mix حسب الجروب والتاريخ، وتوزيع Programme/Category،
والتعميم/الضغط/المراقبة. readiness تحجب غير المدعوم. لا تدعِ أن كل الكيتات مكتملة.

ملاحظة تعاون: فرع LMS المحلي بقي كما هو، لكن HEAD تقدم بفعل عمل آخر أثناء الجلسة. لا تُعده إلى SHA الفحص الأولي ولا تنظف تغييرات الزملاء. إصدار المصدر المنشور أعلاه متحقق مستقلًا عن الفرع المحلي.


بعد تدوير رمز القراءة، حدّث قيمة الربط في Evidrise وأعد تشغيل خدماته المعنية، ثم
شغّل `sync_lms_source --full` مرة واحدة. الـcursor مرتبط بنطاق/بصمة credential القديمة؛
bootstrap يثبت checkpoint جديدًا ويحافظ على النسخ والدرجات والحقوق القائمة. حافظ على
نفس namespace والـmodule IDs عند تجديد credential فقط. لا تطبع الرمز ولا تبدل .env كله.
