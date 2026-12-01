# Kit 01 — عقد القراءة المنشور

المصدر `https://lms.kentbusinesscollege.org` على AWS. الإصدار `1245b3c6ca6911cfa3afdf46d927e7c990c2b775` منشور
بنجاح في [workflow 46719005374](https://github.com/aiteamKBC/LMS_v2/actions/runs/46719005374).
PRs [886](https://github.com/aiteamKBC/LMS_v2/pull/886)،
[887](https://github.com/aiteamKBC/LMS_v2/pull/887)،
[891](https://github.com/aiteamKBC/LMS_v2/pull/891)،
[893](https://github.com/aiteamKBC/LMS_v2/pull/893) مدمجة.

`/login_api/content-export/v1/` يدعم GET لـcapabilities/snapshot/changes
ومحتوى/وسائط المادة. لا models أو migrations أو جداول في LMS. كل SQL على اتصال
مستقل READ ONLY بمهلة وحجم محدود. لا authoring bootstrap أو حساب طالب وسيط.
المصدر يحفظ hash لرمز خدمة مؤقت ونطاقه أربع مواد. Cookies معزولة والردود private/no-store.

المؤشرات موقعة ومحددة بالإصدار؛ تغيير المحتوى أثناء السحب يبطل السحب كله. الحذف صريح
حتى بعد إعادة bootstrap. hash محرك native جزء من النسخة. مفاتيح الإجابات للباكند فقط.
استقلال JSON adapters عن إعداد Django العالمي أصلح فشل المحتوى المنشور دون تغيير
سلوك التطبيق القديم أو بياناته. لا يُستورد تطبيق المصدر في اختبارات SQL الحقيقية.

تصريح الوسائط يُطابق المادة والنشاط والمورد؛ ID مشتق من هوية المرجع. الاستبدال لا
يفتح ملفًا جديدًا لنسخة قديمة صامتًا. private links خمس دقائق، وأنواع الملفات محفوظة.
YouTube العام المثبت في نسخة الطالب يُقرأ محليًا؛ بقية التصاريح تطلب من المصدر عند الحاجة.

30 اختبار مصدر PASS. تحقق HTTPS المنشور PASS: أربع مواد؛ كورس 18 فصلًا/90 نشاطًا،
18 quiz، hash مطابق، ملفات PDF فعلية HTTP 206 وmagic صحيحة، نطاق خارج المسموح 403،
رمز خاطئ 401، وPOST مرفوض. 14 طلبًا/894,771 byte/صفر retries في هذا الفحص.
runtime نهاري `login-api:32` وليلي `night-api:11`؛ التحويل والعدد يظلّان تحت autoscaling القائم. إعدادات الأعمال AWSCURRENT محفوظة.


## التحويل الليلي الفعلي

الـALB target group مشترك بين خدمة النهار وخدمة الليل. سجل CloudTrail أثبت خفض
login-api للصفر بواسطة Application Auto Scaling، وليس تعطلًا في Celery. Night API
كان يحمل نفس الكود بلا إعدادات التصدير الخمسة، فأعاد export_disabled/503. أضيفت
نفس مراجع service secret المقيدة إلى night-api:11 فقط، دون تغيير image أو routing
أو أعداد الخدمات أو autoscaling أو إعدادات الأعمال. Day login-api:32 يحتفظ بإعداداته.

التحقق: rollout الليلي مستقر، ثم HTTPS كامل PASS (المحتوى والملفات وحدود الصلاحية)،
ومزامنة beat تلقائية ناجحة أزالت الخطأ واستعادت cursor بلا نسخ محتوى جديدة. تعافيها
استخدم 3 طلبات/3,448 byte/صفر retries/صفر نسخ جديدة. الدليل في
[SOURCE-NIGHT-20261201.json](../SOURCE-NIGHT-20261201.json).
تجديد رمز الخدمة لاحقًا يجب أن يحدّث مراجع الخدمتين؛ لا تُرجع عداد النهار إلى3 ليلًا.
