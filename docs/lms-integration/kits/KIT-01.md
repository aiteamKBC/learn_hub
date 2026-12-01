# Kit 01 — عقد القراءة

المصدر الفعلي `https://lms.kentbusinesscollege.org` على AWS، وليس مسار VPS القديم.
الكود مدمج في [PR 886](https://github.com/aiteamKBC/LMS_v2/pull/886)،
[PR 887](https://github.com/aiteamKBC/LMS_v2/pull/887)،
و[PR 891](https://github.com/aiteamKBC/LMS_v2/pull/891).
النسخة الأخيرة `1776137a7dbc202a0c6c09d4b202433471bcd0ca`.

المسار `/login_api/content-export/v1/` يدعم GET فقط:
`capabilities`, `snapshot`, `changes`, `modules/{id}/content`, `modules/{id}/media`.
الخدمة تحتاج bearer مؤقتًا، يُحفظ hash فقط في المصدر، ومحددة بأربع مواد للاختبار.
لا models أو migrations أو جداول جديدة في الـLMS. SQL على اتصال مستقل READ ONLY،
بمهلة وحدود للصفحات والحجم. لا authoring bootstrap ولا استيراد لحسابات الطلاب.

المحتوى مقيد بإصدار. تغيير أي صفحة يُبطل السحب كله. الحذف صريح، بما فيه السجل
المحذوف فعليًا عند إعادة bootstrap. المؤشر موقّع بمفتاح خادم المصدر. طلبات الخدمة
تُعزل عن cookies قبل middleware الجلسة؛ الردود private/no-store.

الـQuiz يحمل hash لمحرك التصحيح native. لا يصل مفتاح الإجابات للمتصفح.
روابط الوسائط تُمنح بعد اختيار مورد مسموح من نفس النشاط؛ المورد له ID مشتق من
المرجع نفسه، حتى لا تتبدل وسائط نسخة طالب قديمة صامتًا. الروابط الخاصة موقعة لخمس
دقائق. المصادر الخاصة غير المدعومة تفشل صراحة. aliases المكررة تُدمج وأنواع المرفقات محفوظة.

التحقق: 29 اختبار مصدر PASS، وقراءة فعلية READ ONLY لثلاث عينات ولكورس Recorded آخر.
هذا الدليل المحلي لا يغني عن تحقق HTTPS المنشور. يجري النشر المتسلسل من main عبر
workflow المصدر؛ لا نغيّر image tags أو نتجاوز CI يدويًا.
