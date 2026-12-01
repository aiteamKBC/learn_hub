# استئناف الربط

اقرأ [ROADMAP](ROADMAP.md) للحالة الحالية؛ تقرير Kit 00 تاريخي.
الاتجاه من LMS إلى Evidrise فقط. المستخدم أجاز التنفيذ والإعدادات والنشر.
لا تسأله مجددًا عن نفس التفويض. لا تُنشئ جداول في LMS ولا حسابات لطلاب Evidrise فيه.

المصدر AWS eu-west-2، cluster `lms-staging-cluster`؛ package `content_export` على
main في commit `1776137a7dbc202a0c6c09d4b202433471bcd0ca`. PRs 886/887/891 مدمجة.
انتظر workflow المصدر المتسلسل ولا تتدخل أثناء rolling deployment. runtime الخدمة
يضيف خمسة مراجع secrets للـlogin-api فقط؛ إعدادات AWSCURRENT التجارية محفوظة.

Evidrise على `/var/www/lms-demo` في السيرفر المعتمد. migrations المحلية الثلاث
مطبقة في قاعدة مشروعه المنفصلة. كود المرآة والحقوق واللاعب والإدارة يحتاج النشر
والقبول HTTPS النهائي. إعدادات الربط في .env فقط؛ لا تطبعها. نطاق الخدمة أربع مواد.

أوامر التشغيل: `check_lms_source --configuration`, `check_lms_source --inventory`,
`sync_lms_source --module <source ID>`. كل المستورد مخفي. الجدولة تتطلب enabled في
الإعدادات وLmsConnection معًا؛ لا تفتح نشر مواد أو منح حقوق حقيقية تلقائيًا.

الفرعان المحليان محفوظان. لا تنشر BunnySource* أو bunny_collections.py أو ملفات
tmp/output/logs أو .env. لا reset/clean/stash أو تبديل فرع. لا تجمع اختبارات DB
متوازية على نفس test database. runner المحلي يقفل الشبكة على Postgres المحلي؛
full suite لها قاعدة منفصلة `test_lms_full_20261201`.

المتبقي: إنهاء النشر والقبول الحقيقي، توثيق baseline الفحص الشامل، ومعاينة إدارة كاملة،
ثم الأدلة/legacy وربط التوكن/المراحل وLive/Mix بحسب readiness، من غير ادعاء أنها مكتملة.
