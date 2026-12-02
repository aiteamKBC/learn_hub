> Historical discovery only. Current architecture and completion status are in [ROADMAP](../ROADMAP.md) and Kits01–06. The four-material pilot and full curriculum mirrors described in this checkpoint have been superseded by the complete catalogue and on-demand source reads.

> Historical checkpoint: the HOLD and review-only permission scope below describe the initial discovery. The user subsequently authorised implementation and deployment. Deployed HTTPS and separate-project import now PASS; see [ROADMAP](../ROADMAP.md) and [current evidence](../validation-20261201.json). No source database tables were added.

# Kit 00 — اكتشاف Apprentice LMS وعقد الربط مع Evidrise

التاريخ: 2026-12-01. المسؤول عن المراجعة والاختبارات والبوابة: Codex.
المرجع العام: [ROADMAP.md](../ROADMAP.md).

**الحالة: HOLD.** هذا هو التقرير الأولي؛ تحديث الاستكمال في الملحق 16 أدناه وفي [KIT-01.md](KIT-01.md).
مراجعة الكود وخريطة الربط مكتملتان. لا يمكن اعتماد عقد اتصال حي أو
تصنيف بيانات حقيقية قبل إزالة B01 وB02 أدناه. 16 فحصًا ثابتًا PASS؛ اختبارات API/DB/UI
والدرجات الحية لم تُنفذ. هذا التقرير لا يعلن أن الربط أصبح يعمل.

## 1. نطاق هذه الكيت

المطلوب مراجعة الكورس والجروب والأسابيع والمكونات والـQuiz والملفات والفيديو والنتائج،
ثم تحديد مسار ربط قابل للتنفيذ والاختبار بتكلفة محدودة. المخرجات المحلية المسموح بها:

- `docs/lms-integration/ROADMAP.md`
- `docs/lms-integration/kits/KIT-00.md`

لا تعديل application code أو بيانات أو `.env` أو إعدادات أو dependencies. لا تبديل فرع،
ولا تشغيل migrations أو importer أو خادم أو background worker أو اختبارات تطبيق تتصل
بقاعدة مجهولة، ولا SSH أو نشر أو commit/push. المصدر قُرئ من Git objects وGitHub فقط.

## 2. النسخ والسياسات التي روجعت

| العنصر | النسخة/الدليل |
| --- | --- |
| Destination | `E:\learn_hub`، فرع `khaled-ashraf-changes`، HEAD `7f19fccadcde475cba45a4209f0c86e302af5bfb` |
| Source repository | `aiteamKBC/LMS_v2`، ومجلده المحلي `E:\LMS_v2` |
| Source `main` من GitHub | `14677013488061c9bb72eb5fad70d91d2cd810bd`، نسخة ثابتة للمراجعة؛ ليست إثباتًا للنسخة المنشورة |
| Local source tracking ref | `origin/main` المحلي `bd2d0542bacac46d144970789a68dc1040ca0aa8`، أقدم من GitHub |
| Source working branch | `feature/tutors-video-processing-20261129`، HEAD `ee6eff9687bc64040b9d1abb6af04ede7891ba0d`؛ لم نبدله أو نعتمد تغييراته غير المنشورة |
| تعليمات العمل | `CLAUDE.md` في LearnHub، و`AGENTS.md` في LMS؛ مراجعة `docs/STRUCTURE.md` و`docs/build-status.md` ومراجع التصميم والتساؤلات القائمة |
| Workspace السابق | `docs/development-workspaces.md` و`tmp/workspace-preview-20261130/deployment-result.json`؛ الأخير يسجل نشر `e95466b`، وليس نشر هذه الكيت |

قورنت Git blob IDs لـ19 ملف مصدر أساسي بالـtree المثبت على GitHub: 16 مطابقة للنسخة
المحلية من `origin/main`. الملفات الثلاثة المختلفة (`curriculum_api/urls.py` و
`learner_api/my_learning.py` و`frontend/src/router/config.tsx`) قُرئت من GitHub بالـSHA المثبت.
قُرئت ملفات إضافية من نفس SHA. ملف `curriculum_api/views.py` كبير ولم تُرجع أداة الملفات
محتواه؛ تمت قراءة Git blob المحلي بعد إثبات تطابق SHA له: `7e9d8b45485a888f813a97e2eec4cb7d5ad1cc3e`.

في LearnHub كانت هناك تغييرات Bunny سابقة: `backend/apps/catalog/models.py` معدل،
و`backend/apps/catalog/bunny_collections.py` وbrief داخل `docs/milestones/` ومجلدا
`output/` و`tmp/` غير متتبعين. لم تُعدل. تحليل التطبيق اعتمد committed HEAD.
في LMS وُجد عمل محلي واسع؛ عدد status entries تغير أثناء المراجعة من 1787 إلى 1789
بدون كتابة من هذه الكيت. ظل الفرع وHEAD كما هما؛ لذلك لا ندعي تطابق حالة أعمال الزملاء
بالكامل قبل/بعد، ولا نحاول تنظيفها.

## 3. النتيجة الأساسية

المنهج متاح في المصدر بمفاتيح وأسطر أسابيع ومكونات فعلية. لكن واجهة My Learning
هي عرض **خاص بطالب Apprentice مسجل**؛ ليست API كتالوج محايدة قابلة للاستخدام مباشرة.
يوجد أيضًا محتوى قديم مستورد في المصدر، وله مسار عرض وتصحيح مختلف عن Module Builder.

بناء الرابط الصحيح يحتاج adapter يقرأ محتوى مصرحًا دون حساب طالب وسيط، ويحول الهوية
والأنواع والإصدارات والوسائط. Evidrise يعرض المحتوى ويمسك نتائج طلابه محليًا.
لا ننسخ progress أو attendance أو evidence أو درجات طالب من المصدر.

## 4. أدلة الكود المثبتة

روابط LMS التالية مثبتة على SHA المراجعة، وليست `main` المتحرك:

| Ref | ما يثبته المصدر |
| --- | --- |
| S01 | [curriculum models:74](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/models.py#L74): `module_catalogue_id` المفتاح، programme/cohort/group، أسابيع ومكونات وهويات وحذف وفصل للمكتبة |
| S02 | [structure projection:21959](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/views.py#L21959): payload المنهج؛ dates/status/group والـweekStructure والـsettings |
| S03 | [module resolver:17867](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/views.py#L17867): aliases مقابل المفتاح المخزن؛ بعض lookup paths أوسع تكلفة |
| S04 | [structure GET:27859](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/views.py#L27859): alias `training-module-` قد يجهز بيانات ويربط training row أثناء GET |
| S05 | [API gate](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/login/api_gate.py#L109): جلسات وأدوار؛ curriculum وquiz console للـstaff مع استثناءات محددة |
| S06 | [My Learning:920](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/learner_api/my_learning.py#L920): learner_self_or_staff، canonical profile، cache، تفاصيل خاصة بالطالب |
| S07 | [frontend routes:608](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/frontend/src/router/config.tsx#L608) و[My Learning API](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/frontend/src/api/myLearning.ts#L32): المسار الفعلي المعتمد |
| S08 | [StudentMaterial](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/frontend/src/pages/learner/my-learning/StudentMaterial.tsx#L1) و[workspace access](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/frontend/src/hooks/useLearnerWorkspaceAccess.ts#L5): video/slides/material/attempts وفرق self/preview |
| S09 | [native quiz grading:320](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/learner_api/quizzes.py#L320): أنواع وقواعد التصحيح؛ submission يحفظ progress/audit، وليس pure grading endpoint |
| S10 | [legacy quiz definition:97](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/learner_api/subject_content.py#L97): readiness وanswer resolution وgrader منفصل للمحتوى القديم |
| S11 | [material storage:32](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/learner_api/material_storage.py#L32): توقيع روابط private storage ودعم provider routing؛ PDF وOffice preview/proxy |
| S12 | [session results:899](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/session_results.py#L899): assignment scope ونتائج/ملفات الجلسة، إخفاء artifacts وrecording readiness |
| S13 | [module changes:281](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/module_live.py#L281): revision/fingerprints وتحديثات module مستهدفة، وليست export cursor لكل الكتالوج |
| S14 | [pagination:13311](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/views.py#L13311): page/page_size بحد 250، لكن slicing بعد بناء results |
| S15 | [read model events](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/read_models/models.py#L35): outbox داخلي للـread models، لا يثبت وجود feed تكامل خارجي مع retry/ack |
| S16 | [learner progress:1113](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/learner_api/models.py#L1113): المراجع والدرجات والتوقيت والسجل المحلي للطالب بالمصدر |
| S17 | [group schedule migration](https://github.com/aiteamKBC/LMS_v2/blob/14677013488061c9bb72eb5fad70d91d2cd810bd/backend/curriculum_api/migrations/0024_split_group_schedule_drop_group_dates.py#L6): إلغاء group start/end لصالح نمط جدول؛ لا نفترض وجود dates في ORM الجروب |

مراجع Destination أدناه relative إلى هذه الوثيقة؛ المراجعة على HEAD المبين أعلاه:

| Ref | الموجود بالفعل وحدوده |
| --- | --- |
| D01 | [catalog/models.py](../../../backend/apps/catalog/models.py): Course/Version/Lecture وstable `lecture_key`؛ Programme/Category/CatalogueEntry؛ `RecordingSource` metadata OneToOne مع Course |
| D02 | [catalog/recordings.py](../../../backend/apps/catalog/recordings.py): bundle import مقصود للـmetadata فقط، يتجاهل videos/URLs/tokens؛ ليس مزامن محتوى LMS |
| D03 | [learning/models.py](../../../backend/apps/learning/models.py): Enrollment/QuizAttempt/Submission/Files/Progress؛ ملكية شخصية أو شركة وحماية مراجع تاريخية |
| D04 | [learning/grading.py](../../../backend/apps/learning/grading.py) و[services.py](../../../backend/apps/learning/services.py): grader وattempt transaction/locking وإعادة نفس المحاولة المفتوحة |
| D05 | [learning/api.py](../../../backend/apps/learning/api.py): player/lecture/resource/quiz/assignment مع التحقق من التسجيل والوصول؛ صالح للتوسيع بعد عقد الأنواع والدفعات |
| D06 | [platform/outbox.py](../../../backend/apps/platform/outbox.py): نشر الحدث مع المعاملة، dispatch بعد commit، backoff؛ المستهلك مطالب بالـidempotency |
| D07 | [platform/models.py](../../../backend/apps/platform/models.py): entitlements وaccess audit وwebhook inbox؛ لا يعني أن كل متطلبات الربط منفذة |
| D08 | [build-status.md](../../build-status.md): كتالوج KBC معلومات فقط؛ suite الموثق غير أخضر: 652 اختبارًا، 8 failures و73 errors وskip واحد؛ لم نعد تشغيله هنا |

## 5. خريطة الهوية والملكية

| المصدر | الهوية التي نحتفظ بها | التمثيل المقترح في Evidrise |
| --- | --- | --- |
| Connection | معرف مستقل للمثيل/البيئة | namespace يمنع تصادم IDs بين test وproduction أو LMS آخر |
| Programme / Cohort / Group | IDs المصدر كنصوص opaque، لا اسم أو slug مشتق | Source hierarchy للتتبع؛ mapping منفصل إلى KBC Programme/Category |
| Delivered module | `module_catalogue_id` المخزن، مع programme/cohort/group refs | سجل SourceModule ووصلة CourseDelivery للمادة التسويقية |
| Week | `id` + parent module ref | SourceWeek/version وترتيب محفوظ؛ week number ليست هوية |
| Component | `id` + module/week refs | SourceComponent مع مراجع revisions وstable local lecture identity |
| Quiz / Question / Answer | IDs فعلية ونوع engine وإصدار التعريف | snapshots server-only، ومحاولات محلية تشير لنفس الإصدار |
| Session / Occurrence | series/session ID وoccurrence ID، لا عنوان الاجتماع | schedule وreplay scope مرتبطان بالدفعة الصحيحة |
| Artifact / File / Video | معرف source asset وprovider locator ثابت | مرجع وسائط محمي؛ الرابط الموقع قيمة مؤقتة وليست PK |
| Evidrise learner | User/Enrollment المحليان | لا نستخدم email أو اسمًا لمطابقة طالب Apprentice |

القيد المقترح للمرآة `UNIQUE(connection_id, entity_type, external_id)`، مع FKs **محلية**
للأصل. الـID النصي opaque؛ لا نعتمد أن كل سجل يبدأ بـ`MOD-` أو UUID. الـmodule له PK
مستقل؛ group_id خاصية علاقة تحفظ بتاريخها، وليس اسمًا نكوّن منه هوية متغيرة.
اسم المصدر، display title، slug العرض حقول منفصلة. clone/copy بID جديد سجل جديد؛
`copied_from_id` مرجع provenance ولا ينقل progress أو حقوقًا تلقائيًا.

هذه أسماء مفاهيم مقترحة وليست migrations جاهزة. `RecordingSource` OneToOne الحالي
و`Course.live_version` لا يحلان وحدهما عدة دفعات لنفس المادة. قبل اللاعب نحدد binding
لـEnrollment → delivery → content version، وإلا قد يحصل طالبان على تسجيلات جروبين مختلفين.

لا ننسخ snapshots من `raw_payload/settings_json` إلى public response كما هي. التصدير
والعرض بقوائم حقول مسموحة، ويستبعد answer keys وPII وأسرار/روابط الاجتماعات غير المصرح بها.

## 6. شاشات الطالب والـAPI الحالي

لم يظهر route مستقل باسم `HiddenLearner` في مسارات `main` التي روجعت. التفسير العملي
المستخدم هنا هو واجهة learner مع staff preview. المرجع الفعلي:
`/learner/my-learning/:kind/:id`، وWeekly Learning وvideo-watch/StudentMaterial.
نأخذ منها سلوك الأسابيع والمكونات، مع واجهة وهوية وصلاحيات Evidrise؛ لا ننقل router أو
auth أو نظام ساعات apprenticeship وworking-hours تلقائيًا.

| Endpoint موجود بالمصدر | الاستخدام الحالي | حكم التكامل |
| --- | --- | --- |
| `GET /curriculum_api/curriculum/programmes/` و`modules/?compact=1` | قوائم staff؛ group/cohort/programme filters | أساس مرجعي؛ ليس عقد export خدمة محدودًا، وبعض المسارات تبني قوائم كاملة أو تطلب refresh |
| `GET /curriculum_api/curriculum/modules/{id}/structure/` | authoring structure وrevision | stored ID ضروري؛ alias GET قد يكتب. لا نستدعيه حيًا باعتباره مضمون القراءة فقط |
| `GET /curriculum_api/curriculum/live/?watch=module:...` | counters لنطاق 1–8، feature gated | إشارة تغيير للمحرر؛ لا enumeration للمحتوى الجديد، ولا ضمان replay لحذف/أحداث تكامل |
| `POST /curriculum_api/curriculum/modules/{id}/changes/` | مقارنة revision وfingerprints و`unchanged`؛ الدالة موثقة بلا كتابة | primitive مفيد؛ يلزمه auth/export عقد، وحسم coverage للحذف والـquiz والجدول والملفات |
| `GET /learner_api/my-learning/{kind}/{pk}/modules/{subject_id}/` | تعريف+جدول+progress لطالب محدد | لا يُستخدم بحساب طالب وسيط؛ سيخلط الخصوصية وحقوق المصدر |
| `GET /learner_api/dashboard/{kind}/{pk}/weekly/plan/{week_id}/` | أسابيع ومكونات خاصة بخطة الطالب | مرجع سلوك؛ learner identity/ownership مطلوبان |
| `GET /learner_api/quizzes/{id}/` | quiz بعد scrub للمفاتيح | نموذج طالب؛ لا يكفي للحصول على trusted grading definition بالسيرفر |
| `POST /learner_api/quizzes/{id}/submit/` | grading + progress + tracking + audit بالمصدر | ممنوع استخدامه لتخزين محاولات Evidrise؛ يولد آثارًا بالمصدر |
| `GET /learner_api/session-results/{kind}/{id}/{series}/...` | join/results/artifacts/watch لجلسات الطالب | مرجع لعزل الدفعة والـhidden artifacts؛ يحتاج service media contract مستقل |

سياسات الـAPI gate مبنية أساسًا على جلسات وأدوار. وجود HMAC لمسارات HR integrations
وOAuth للـMCP لا يثبت وجود حساب خدمة يصدّر المنهج بصلاحيات محدودة. لم نجد في المسارات
التي روجعت عقدًا مكتملًا موثقًا لذلك؛ هذه ليست مراجعة أمنية شاملة لكل مشروع LMS.

### العقد المقترح — غير منفذ

- `ContentSourcePort`: capabilities/schema version، initial snapshot paged، changes cursor،
  module revision، quiz definitions وإشارات schedule/assets/deletions.
- `MediaSourcePort`: طلب قراءة محدود لـasset/component/occurrence بعمر قصير وscope واضح؛
  لا كشف storage keys، ولا مرور فيديو كامل دائمًا عبر API التطبيق.
- Source API مقترح تحت namespace تكامل versioned؛ أسماء endpoints النهائية في Kit 01.
  حساب خدمة read-only لمحتوى allowlist، لا جلسة staff عامة ولا impersonation.
- metadata envelope: `schema_version`, `snapshot_id`, `source_as_of`, `next_cursor`,
  `changes_cursor`, `items`, `complete`؛ ولكل item: identity/parents/revision/op/payload.
- cursor opaque ومربوط بنطاق الاتصال والفلتر. server DB pagination مستقر، لا slicing
  قائمة بُنيت كاملة. snapshot ثابت أو watermark وترتيب محكم يمنع فقد تغييرات أثناء النقل.
- deletion/tombstone وdetach/archive واضحان؛ غياب عنصر في صفحة أو timeout ليس حذفًا.
  انتهاء cursor يعيد bootstrap مراقبًا؛ لا حذف قبل snapshot كامل ناجح.
- revision يشمل المحتوى وترتيبه والـQuiz والتواريخ وملفات/جاهزية الوسائط، أو revisions
  فرعية واضحة. timestamps وحدها لا تكفي: بعض أعمدة Quiz nullable، والحذف يحتاج سجلًا صريحًا.
- توقيع الخدمة لا ينشئ meeting أو enrollment أو progress أو upload أو paid AI job.
  قد يسجل access audit محدودًا ومعلنًا؛ أي أثر تشغيلي يحتاج توثيقًا واختبارًا.

هذا يحتاج تحديد نطاق منفصل لأي تعديل داخل LMS. التفويض الحالي للقراءة وكتابة هذين
الملفين في LearnHub فقط؛ لا نحول اكتشاف الحاجة إلى تعديل المصدر تلقائيًا.

## 7. كل أنواع المحتوى المطلوبة

| النوع/المورد | الموجود بالمصدر | المطلوب في Evidrise قبل إعلان الدعم |
| --- | --- | --- |
| Video | component video وBunny/assets وplayer | ready state، authorised playback، seeking/range واستئناف وتبديل جودة، token refresh آمن |
| Reading | body/HTML وattachments | sanitisation، ترتيب وحفظ التقدم، صور وروابط مسموحة |
| PDF | private storage/مراجع مستوردة | عرض وتحميل مصرح، range، انتهاء رابط/تجديده، ملف مفقود/فارغ |
| PPT/PPTX | SlideDeckViewer/Office/storage paths | عرض الشرائح أو بديل تنزيل مصرح، فشل التحويل، عدم نشر signed URL عام |
| Podcast | component podcast/audio media | صوت وتشغيل/استئناف وتوقيت، captions/transcript إن وجدت |
| Quiz | native packages ومحتوى قديم له grader مختلف | contract وreadiness وserver grading وتكافؤ ونصوص/صور محفوظة |
| Reflection | component وتعليقات ومتطلبات | مدخلات محلية، أهلية/اعتماد حيث يلزم؛ لا استدعاء AI مدفوع تلقائيًا |
| Assignment/evidence | requirements ورفع ملفات وتقييم | ربط صحيح بالمحاولة/المكون، private upload/download، validation/review/history |
| Checkpoint | نوع component مستقل | تعريف completion من المصدر؛ لا اعتباره article أو مكتملًا افتراضيًا |
| Live session | series/occurrences/جدول/artifacts | scope الجروب، إعادة الجدولة/الإلغاء، تسجيل غير جاهز/مخفي، rights مستقلة |
| Resources/tables/links | HTML/settings/material sources متعددة | whitelist وتطبيع typed؛ unsupported يظهر كنقص يمنع الدراسة، لا يسقط بصمت |

وجود نوع داخل ORM ليس إثباتًا أن ملفاته أو الفيديو أو answer key جاهزة حاليًا.
لا نفرض أن كل storage هو S3: `material_storage` يختار عبر إعدادات المصدر بين provider
paths، بينما LearnHub يملك إعدادات ملفات مستقلة. نحفظ reference ونطلب تصريح قراءة
محدودًا من المصدر، بدل استبدال connection strings أو نقل أسرار التخزين.

## 8. Recorded / Live / Mix: الزمن مقابل الجاهزية

التصنيف لكل **نسخة تقديم مادة وجروب**. المصدر يقدم module `startDate/endDate` وweekly
schedule وsession occurrences. بعض ORM models غير managed ولا تعلن كل أعمدة الجدول؛
لذلك نراجع عقد التصدير والمخطط الفعلي ولا نستنتج المواعيد من اسم المجموعة أو upload date.

| الحالة | النتيجة المقترحة | شرط النشر |
| --- | --- | --- |
| البداية في المستقبل | Live / Upcoming | اختيار الأدمن والحد الأدنى للإعلان؛ وجود محتوى مبكر لا يحوله Recorded |
| بدأ ولم تنته فترة تقديمه | Mix / In progress | حقوق القادم والسابق واضحة؛ تسجيلات السابق ready قبل إتاحتها |
| النهاية مضت وكل الجلسات المطلوبة انتهت والمحتوى كامل | Recorded / Candidate | completeness مثبت، ومعاينة وموافقة الأدمن؛ يبقى Off قبلها |
| النهاية مضت لكن توجد جلسة مستقبلية أو تسجيل/Quiz مطلوب مفقود | Review / Incomplete | لا يتحول Recorded جاهزًا تلقائيًا |
| dates ناقصة/غير صالحة، end قبل start، أو تضارب جدول | Review | تصحيح المصدر أو قرار أدمن موثق مع حفظ السبب |
| source archived/deleted/detached أو جاهزية غير مؤكدة | Quarantined / Withdrawn from new publication | حفظ آخر نسخة والأدلة؛ لا بيع جديد أو كشف محتوى غير مصرح |

التوقيت: instant timestamps بـUTC مع IANA timezone المصدر محفوظة؛ date-only تُفسر
حسب يوم عمل المصدر. انتهاء يوم لا يعني منتصف الليل بتوقيت جهاز المطور. مثال يوم
2026-12-01 وبدء 2027-01-01 = Upcoming؛ هي أمثلة تصميمية وليست بيانات مستوردة.
حدود `start == now` و`end == now` وend-date inclusive تُثبت مع المصدر في العقد، دون افتراض صامت.

الـsource module status `draft` أو `published` وحده لا يثبت أن الكورس انتهى كاملًا.
`completionCriteria` تخص اكتمال تعلم الطالب؛ لا نخلطها بجاهزية الكورس للبيع كتسجيل كامل.
يلزم curriculum readiness/نواقص محتوى محددة، ولا نعوض نقص إثباتها بمجرد مرور التاريخ.

حقوق المشاهدة منفصلة عن التصنيف: طالب Live يرى تسجيلات دفعته، وليس كل أرشيف نفس المادة.
طالب Mix يدخل بإذن واضح للسابق في دفعته والقادم. حضور Teams وحده ليس قرار شراء أو حق
مشاهدة، ولا نضيف شرط حضور جديدًا دون سياسة متفق عليها. `hybrid` في corporate الحالي
يعني online/in-person؛ ليس مرادف Mix المطلوب.

## 9. التصحيح والأدلة: فجوة فعلية يجب إغلاقها

native LMS يدعم `single_choice`, `multiple_choice`, `true_false`, `fill_gap`,
`matching`, `image_matching`, `ordering`, `keywords`، مع rules وتفاصيل answer normalization.
legacy subject quiz له تعريف مختلف وequal-question grading وreadiness خاص به.
Evidrise يدعم حاليًا single/multiple/true-false/matching/fill_blank/short_answer/essay.
أسماء متقاربة لا تعني نتيجة متكافئة؛ image_matching/ordering/keywords غير ممثلة بنفس العقد.

التصميم الموصى به: تعريف Quiz بإصدار و`grading_engine`، محفوظ server-side؛ تنفيذ محلي
لقواعد المصدر واختبارات golden/parity بلا DB write للمصدر. لا RPC إلى submit المصدر.
تعريف غير مكتمل أو نوع غير مدعوم يمنع الجاهزية؛ لا نجاح وهمي أو fallback للدرجة صفر.
الـAI remedial reading بالمصدر قد ينشئ draft progress وطلبًا مدفوعًا؛ خارج هذه المراحل
حتى يُحدد له نطاق وتكلفة منفصلان.

مطلوب قبل Kit 05: كل نوع مستخدم في العينة، نماذج إجابات صحيحة/خطأ/جزئية وحدود النجاح
والتقريب ومحاولات الإعادة وإظهار الإجابة والوقت. تحفظ المحاولة IDs المصدر والمحلي،
content/quiz revision، question/answer/image snapshot عند الحاجة، engine version، درجة
محسوبة في السيرفر، actor، timestamps وidempotency key. الدرجات المرسلة من المتصفح لا تُعتمد.

التقدم لا ينتقل تلقائيًا لمكون جديد لمجرد احتفاظه بالعنوان؛ تغيير revision له سياسة
completion واضحة. تعديل LMS بعد التسليم لا يعيد تقييم محاولة قديمة ولا يغير ما رآه الطالب.
ملفات الأدلة ملك طالب/شركة محلية، وروابطها خاصة، ولا تُعاد إلى طلاب المصدر.

## 10. التكلفة والأحداث والكاش والترحيل

- الوارد يُراجع schema/identity/parent/revision قبل commit. الـcheckpoint لا يتقدم إلا
  بعد حفظ الصفحة بنجاح؛ rollback عند الخطأ، replay idempotent، وquarantine للمخالف مع سجل سبب.
- initial snapshot مجزأ وقابل للاستكمال؛ delta بعده. تحديث قديم أو مكرر لا يستبدل الأحدث.
  لا نشر آلي أثناء bootstrap، ولا إخفاء يدوي يتم إلغاؤه بمزامنة لاحقة.
- source events الداخلية الموجودة لا تكفي وحدها؛ نحتاج عقد cursor/replay/deletions،
  أو producer outbox مع consumer inbox وdedupe وreconciliation محدود.
- فصل content revision عن admin display revision؛ تعديل غلاف لا ينقل الفيديو ولا يعيد
  حساب درجات. refresh لصفحة الطالب لا يبدأ catalogue sync.
- media signing مستهدف بعد entitlement check؛ لا مفتاح Bunny/S3 في React، ولا نسخ
  كل ملف إلى قاعدة Evidrise أو proxy دائم للفيديو بدون مبرر وقياس.
- timeout/429/5xx: retries محدودة وjitter واحترام Retry-After، circuit breaker ومراقبة
  sync lag. 401/403 خطأ وصول يظهر للأدمن، وليس retry loop أو إيقاف صلاحيات الحماية.
- سجل تكلفة قبل/بعد: requests حسب العملية، bytes، duration/p95، SQL queries/rows، cache
  hit/miss، retries/429، worker queue/lag. لا أرقام تسعير أو أداء مزعومة قبل القياس.
- الإشعار يصدر مرة عند انتقال محتوى منشور ومصرح إلى available، لا عند كل import retry؛
  تعديل/إلغاء موعد قابل للتحديث وليس رسائل مكررة. secret URLs لا توضع في notification payload.
- additions لاحقًا بمigrations محددة وRLS/FKs/indexes/unique constraints محلية. ممنوع
  إسقاط/إعادة كتابة جداول قديمة لتسهيل الاستيراد. backup/restore/rollback قبل تشغيل production.
- rollback يوقف الاتصال/jobs والنشر الجديد ويحافظ على snapshots والشراء والدرجات؛
  ليس حذفًا جماعيًا للمرآة. لا نسحب evidence أو attempts من سجل طالب سجل بالفعل.
- HTTPS/source host allowlist، منع redirects لعناوين داخلية/SSRF، حدود حجم ونوع ملفات
  وعقود HTML، access audit بدون token أو PII، وتدوير/إلغاء حساب الخدمة لاحقًا.

## 11. فحوصات Kit 00 المنفذة

نُفذت قراءة Git/AST ونصوص بلا import لتطبيق Django وبلا شبكة إلى LMS نفسه. المراجعات
من GitHub جلبت كودًا فقط. لا fixtures ديمو شُحنت إلى التطبيق ولا اختبارات DB أو Teams.

| ID | المتوقع | الفعلي والدليل | النتيجة |
| --- | --- | --- | --- |
| C01 | هوية module PK منفصلة عن العنوان | AST: `module_catalogue_id`, primary_key في S01 | PASS |
| C02 | parent IDs للأسابيع والمكونات | AST: module_catalogue_id/week_id في S01 | PASS |
| C03 | حصر أنواع component | TYPE_CHOICES بها 8 أنواع، موثقة في §7 | PASS |
| C04 | تمييز حذف/فصل/نسخ المحتوى | deleted_at/is_programme_deleted/library_state/copied_from_id موجودة | PASS |
| C05 | مواعيد وعلاقة تقديم المادة | startDate/endDate/groupId/cohortId في S02 | PASS |
| C06 | كشف GET ذي أثر | ensure_training_module_authoring_structure وlink_training_row_to_catalogue في S04 | PASS |
| C07 | فهم تكلفة pagination الحالي | slicing مبني على results قائمة في S14؛ لا نعتمده كkeyset DB | PASS |
| C08 | وجود revision comparison مستهدف | known_revision == revision وunchanged في S13 | PASS |
| C09 | تحديد scrub وgrader native | _scrub_answer_key و_grade_question في S09 | PASS |
| C10 | عدم تجاهل grader القديم | grade_quiz في S10 مستقل | PASS |
| C11 | توقيع وسيط للتخزين | read_url/presigned_read_url في S11 | PASS |
| C12 | هوية lecture محلية مستقرة | lecture_key في D01 | PASS |
| C13 | ملكية محلية ومراجع تاريخية | QuizAttempt(MixedTenantModel) وPROTECT في D03 | PASS |
| C14 | منع double-submit الحالي أساس صالح | select_for_update للمحاولة في D04؛ لم يُختبر التنافس runtime | PASS |
| C15 | إعادة استخدام outbox | transaction.on_commit في D06؛ ليس ادعاء exactly-once delivery | PASS |
| C16 | الاستيراد القديم metadata فقط | whitelist صريح في D02؛ لا مزامنة curriculum ضمنه | PASS |

قراءة 19 blob identity منفصلة: 16 مطابقًا و3 مختلفة استُخدمت نسختها من GitHub؛ ليست
اختبارات application إضافية. لا تعني نتائج C01–C16 أن API المنشور أو التصحيح أو UI ناجح.
الأدلة القابلة لإعادة الفحص هي الروابط المثبتة أعلاه وأسماء الرموز وشروط التحقق في الجدول.

فحص الوثيقتين: 12 رابط ملفات محلية صحيح، code fences متوازنة، 16 صف نتيجة ثابتة،
و51 سيناريو مستقبلي بمعرّفات غير مكررة. الفرع وHEAD في LearnHub كما هما. بعد استبعاد
مجلد التوثيق الجديد، SHA-256 لنص status يطابق بداية العمل:
`717ffa86ad81889f20757c33186430bc0d421de298f8c444173ba12e238368bd`.
فحص `git diff --check` للملفات المتتبعة مرّ؛ الملفات الجديدة روجعت منفصلة لأنها غير متتبعة.

## 12. مصفوفة قبول الرحلة — الاختبارات المطلوبة عند التنفيذ

كل الحالات التالية **NOT RUN في Kit 00**. المتوقع محدد ليصبح test executable في الكيت
المختصة؛ لا نسجل نجاحًا من inspection، ولا نستخدم بيانات طلاب حقيقية كـfixtures.

| ID / Kit | الإعداد أو المسار | المتوقع الذي يجب اختباره |
| --- | --- | --- |
| A01 / 01 | anonymous/invalid/expired service credential | رفض بلا بيانات، بلا fallback إلى admin |
| A02 / 01 | credential لمصدر/برنامج خارج allowlist | رفض على مستوى object/property، لا metadata أو signed link مسرب |
| A03 / 01 | قراءة snapshot/changes/media | لا enrollment/progress/meeting/upload/AI call بالمصدر |
| A04 / 01 | native authored + imported legacy module | كل نوع له adapter موثق، unknown schema يقف واضحًا |
| A05 / 01 | 3 عينات منقحة: ended/future/ongoing | IDs/dates/status/occurrences/asset readiness يمكن تتبعها للمصدر |
| A06 / 01 | صفر/صفحة/صفحات كثيرة وتحديث أثناء النقل | snapshot/cursor مكتمل وثابت؛ لا gaps أو تكرار فعال |
| A07 / 01 | child يتيم أو duplicate ID/parent خاطئ | quarantine/validation، لا ربط باسم أو تخمين |
| A08 / 01 | capability/schema تغيّر أو cursor انتهى | خطأ actionable وإعادة تهيئة مراقبة، لا حذف محتوى |
| S01 / 02 | initial ثم sync بلا تعديل | لا صفوف أو media نقل مكرر؛ delta محدودة |
| S02 / 02 | تعديل واحد في أسبوع/Quiz/جلسة/ملف | فقط aggregate المتأثر؛ revision وكاش صحيحان |
| S03 / 02 | تعطل أثناء الصفحة ثم restart | استكمال من آخر commit؛ لا تقدم cursor قبل الحفظ |
| S04 / 02 | أحداث مكررة/قديمة/متزامنة/بترتيب معكوس | نتيجة نهائية واحدة صحيحة بلا فقد أحدث نسخة |
| S05 / 02 | archive/delete/detach/restore/clone | tombstone واضح، history محفوظ، clone لا يرث تقدمًا |
| S06 / 02 | ناقص تاريخ/end<start/boundary/DST/holiday/reschedule | Review عند التضارب؛ التصنيف على تقديم المادة لا اسمها |
| S07 / 02 | end مضى ولكن future occurrence/recording ناقص | لا Recorded جاهز وهميًا |
| S08 / 02 | timeout/429/5xx/401/403 وburst | budgets/backoff/circuit واضحة، لا full reload أو retry storm |
| M01 / 03 | item جديد ثم import مجدد | Off دائمًا حتى قرار الأدمن |
| M02 / 03 | تعديل عنوان/صورة/كابشن ثم source rename | الربط ثابت وتعديل الأدمن محفوظ؛ source value قابلة للمراجعة |
| M03 / 03 | برنامج واحد به مواد، ومادة لها أكثر من تقديم | توزيع صحيح وmanual mapping؛ لا نسخ عشوائي للـCourse |
| M04 / 03 | ربط مادة بغير برنامجها ثم تصحيحها | عرض Home/detail يتحدث دون فقد history أو نقل حقوق بالخطأ |
| M05 / 03 | archive/restore ثم sync | لا حذف أدلة أو تسجيلات؛ الاستعادة لا تتجاوز readiness |
| M06 / 03 | نشر مادة ناقصة/unsupported، تبديل on/off متزامن | رفض معلل، audit، إبطال الكاش؛ لا ظهور من cache قديم |
| L01 / 04 | كورس Recorded كامل بأسابيعه وكل أنواعه | الترتيب وعدد وHTML/resources مطابقون دون omissions |
| L02 / 04 | video seek/refresh/network drop/token expiry | استئناف سليم وتجديد تصريح بعد إعادة فحص الحق |
| L03 / 04 | PDF/PPT/audio/image مفقود/غير جاهز/مخفي/كبير | حالة خطأ دقيقة وبديل مصرح، لا URL عام أو completion كاذب |
| L04 / 04 | نسخ asset URL أو ID إلى مستخدم/شركة/جروب آخر | رفض؛ cache لا يتجاوز entitlement أو RLS |
| L05 / 04 | desktop/mobile/keyboard/loading/empty/error | تجربة قابلة للاستخدام من مكونات Evidrise وبهوية Evidrise |
| Q01 / 05 | كل نوع Quiz وإجابات صح/خطأ/جزئية وحدود pass | grade/rounding/max/feedback مطابق لمحرك المصدر المثبت |
| Q02 / 05 | matching duplicates/image/order/keywords/fill aliases | لا تحويل ناقص؛ parity أو منع نشر معلل |
| Q03 / 05 | مفاتيح صحيحة داخل payload أو inspect/cache | لا leak قبل سياسة reveal، لا سؤال غير مصرح |
| Q04 / 05 | بدأ محاولة ثم عدّل LMS سؤالًا/صورة/حذفه | المحاولة تبقى على snapshot القديم، والجديدة على الإصدار المسموح |
| Q05 / 05 | double submit/retry/concurrency/forged score | محاولة ونتيجة فعالة واحدة، حساب server-side، audit محفوظ |
| Q06 / 05 | retake/time limit/reveal/manual grading | policy مصدرة أو قرار واضح، لا اختيار default تجاري صامت |
| Q07 / 05 | رفع دليل نوع/حجم غير مسموح، أو تنزيل ملف غيره | تحقق ورفض مناسب، ملكية صحيحة، لا آثار بالمصدر |
| Q08 / 05 | تعديل محتوى بعد completion/certificate | لا إعادة كتابة history؛ سياسة إعادة الاكتمال موثقة |
| P01 / 06 | غير مشترٍ/مشترٍ/مسند له/اتفاق غير مكتمل | server-side access مناسب؛ UI وحده لا يمنح الحق |
| P02 / 06 | شراء/توكن/تكرار webhook/ضغطتان/فشل transaction | خصم ومنح وإشعار مرة واحدة أو rollback كامل |
| P03 / 06 | refund/revocation/change role/company/plan | تنتهي الحقوق الصحيحة ويُبطل كاشها؛ التاريخ محفوظ |
| P04 / 06 | programme purchase/module purchase/dup enrollment | حقوق المنتج المختار فقط وفق سياسة بيع معتمدة |
| V01 / 07 | future start + early content upload | يبقى Upcoming؛ لا بدء Live من مجرد upload |
| V02 / 07 | shift/cancel/replace series أو جلسة مكررة | جدول وهوية وحقوق صحيحة؛ لا meeting mutation بالمصدر بسبب العرض |
| V03 / 07 | ended session وrecording processing/failed/hidden/ready | لا replay قبل الجاهزية والإذن، انتقال واحد للإتاحة |
| V04 / 07 | طالب Live من أول الدفعة | تسجيلات دفعته فقط؛ لا أرشيف دفعات أخرى |
| X01 / 08 | late join بعد أسابيع وباقي جلسات مستقبلية | السابق المصرح Recorded والقادم Live لنفس تقديم المادة |
| X02 / 08 | انتقال Live→Mix→Recorded أو تمديد النهاية | عرض صحيح، لا توسيع حقوق بأثر رجعي، لا فقد تاريخ |
| X03 / 08 | شخصان نفس المادة بجروبين أو وقت انضمام مختلف | metadata المشتركة لا تخلط playback/meetings/progress |
| N01 / 02–09 | duplicate events/caption-only/Off→On | لا notification storm؛ متلقون وروابط وdedupe صحيحة |
| O01 / 09 | مصدر متوقف/Redis متوقف/worker crash/cursor gap | بقاء آخر نسخة مكتملة؛ recovery وalert بدون فقد أو تكرار |
| O02 / 09 | عينة كبيرة وزيارات متزامنة | قياس requests/bytes/SQL/p95/cache، قبول الميزانية قبل التعميم |
| O03 / 09 | migration/backup/restore/deploy rollback | تشغيل موثق على بيئة منفصلة ثم production مصرح، history سليم |
| O04 / 09 | baseline regressions عبر الأدوار التسعة | لا نقبل فشلًا متعلقًا بالوصول/الدفع/المنهج ونصفه قديمًا بلا دليل |

## 13. العوائق التي تمنع القفل الآن

| ID | الناقص | المسؤول/الخطوة المحددة |
| --- | --- | --- |
| B01 | واجهة service export/read-only مثبتة، أو قرار بإضافتها بنطاق مستقل | Codex يجهز عقدها؛ يلزم إقرار نطاق المصدر قبل أي كود داخل LMS. existing staff session لا تعالج هذا |
| B02 | بيئة المصدر الفعلية ونسخة deploy/schema و3 عينات منقحة | تحديد URL/بيئة قراءة ووسيلة وصول محدودة، أو export بلا PII. Codex يفحص العينات ويكتب النتيجة، وليس المستخدم مسؤول الاختبار |
| B03 | اكتمال recorded readiness وتعريف حدود التاريخ/المنطقة | استخراجها من عقد وبيانات المصدر؛ إن لم توجد علامة جاهزية، نعتمد review checklist ونواقص واضحة ولا ننشر تلقائيًا |
| B04 | quiz parity وتحديد سياسة version/retake/reveal | قائمة فجوات موثقة؛ الإغلاق التنفيذي في Kit 05 قبل أي دراسة محسوبة |
| B05 | متطلبات الهوية/الدفعات لا يغطيها schema الحالي وحده | مراجعة additive schema في Kit 02 وربط التسجيل قبل Kit 04 |
| B06 | relevant baseline test failures | عزل بيئة اختبار ومراجعة failures، وحسم المتعلق بالرحلة قبل الكيت التي تعتمد عليه |

B01 وB02 تمنعان اعتماد عقد الربط وإغلاق Kit 00. B03–B06 متطلبات متابعة لها بواباتها،
وليست ذريعة لتجاهلها أو تشغيل اختبارات إنتاجية. `.env` كامل لا يحل غياب API أو عقد بيانات.

**ما يلزم طلبه لاحقًا:** بيئة المصدر المقصودة، وإقرار طريقة القراءة المحدودة/نطاق إضافة
API إن احتجناه. بعد ذلك أسماء متغيرات اتصال محددة أو مسار ملف محلي آمن؛ لا إرسال أسرار
في المحادثة، ولا نسخ `.env` كامل فوق إعدادات LearnHub أو السيرفر.

## 14. مراجع خارجية للتصميم

- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html#section-3.2):
  قيود مشاركة ردود authenticated requests؛ تطبيقنا المقترح يفصل public metadata عن
  learner responses والتصاريح المؤقتة، مع فحص حق الوصول قبل الكاش.
- [OWASP API1:2023 — Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/):
  الـID ليس إذنًا؛ نختبر ملكية كل enrollment/component/artifact، بما فيها الموارد التابعة.
- [Microsoft Graph delta query overview](https://learn.microsoft.com/en-us/graph/delta-query-overview):
  مرجع لنمط صفحات snapshot ثم token للتغييرات ومتابعة دورة المزامنة.
  هذا اقتباس معماري للنمط، **لا ادعاء أن Apprentice يملك Graph delta API للمنهج**.

المصادر السابقة راجعتها عبر الويب في هذه الكيت. قرارات التصميم مستنتجة من احتياجات المشروع
ومراجعة الكود، وليست وعدًا من هذه المصادر بدعم تفاصيل بعينها في نظامنا.

## 15. ملخص التسليم

الخريطة والعقود والفجوات والاختبارات مكتوبة. لا تغييرات في كود التطبيق أو DB أو env أو
نشر. نزيل B01/B02 ونوثق نتائج فحص العينات قبل إعلان Kit 00 PASS وفتح Kit 01.
لا نعود لاستيراد Bunny المباشر، ولا نطلب من المستخدم تنفيذ مصفوفة الاختبارات بنفسه.

## 16. ملحق الاستكمال بتفويض CLI والإعدادات — 2026-12-01

وصف «مراجعة وتوثيق فقط» أعلاه يسجل التفويض السابق. طلب المستخدم اللاحق أجاز استكمال الخطة
واستخدام CLI والمتغيرات اللازمة محليًا وعلى السيرفر؛ لذلك بُنيت واجهة جرد مصدر محدودة وعميلها
وأضيفت إعداداتها المستقلة. كل التغييرات السابقة غير المتعلقة بالربط محفوظة، ولم نبدل أي فرع.

- المصدر الفعلي `https://lms.kentbusinesscollege.org` على AWS، account `824892928722`، region `eu-west-2`،
  cluster `lms-staging-cluster`. لا يوجد `/var/www/LMS_v2` على سيرفر Evidrise الحالي.
- خدمة curriculum تعمل على task definition `lms-staging-curriculum-api:34`، 3 tasks، rollout مكتمل.
  digest الصورة `sha256:805d5169ff8ea56526f4c167290c6fee455856468295010a604977135de6a8a0`،
  tag الإصدار `c9068c3f06efba9c0850777a761791a4c09cf387`. لا نساوي هذا بـmain اللاحق `1467701`.
- `APP_SECRETS_VERSION` label وليس Secrets Manager VersionId. سر `AWSCURRENT` المستخدم للفحص
  أقدم من بدء tasks المرصودة؛ لا نعتبر label دليلًا على تثبيت نسخة السر داخل task.
- قرأنا مخطط source DB عبر اتصال مستقل يفرض `default_transaction_read_only=on` وstatement timeout.
  لم نشغّل Django المصدر أو migrations أو helpers قد تجهز الجداول أو بيانات الطالب.
- المصدر به 363 module row و68,594 component row، بما فيها الصفوف المؤرشفة. توجد أنواع
  `powerpoint` و`recording_placeholder` بالإضافة للأنواع المعروفة؛ دعم التعلم لها لم يُعلن.
- عينة منتهية: `MOD-20260829115529638580`، 11 أسبوعًا و57 مكونًا نشطًا.
  عينة جارية: `MOD-20260916132543446957B40D238B7516`، 17 أسبوعًا و1,073 مكونًا نشطًا.
  عينة بلا جلسات مجدولة: `MOD-20261001110057418256848067C3F46B`، 16 أسبوعًا و1,753 مكونًا نشطًا.
  لا future-only في استعلام الجلسات المحدد. هذه أوصاف الجدول، وليست تصنيف Recorded/Live/Mix جاهزًا.
- B02 لم يعد «بيئة مجهولة». B01 ما زال يمنع إغلاق البوابة: API الجرد محلي فقط، والـcontent/quiz/media
  غير مدعومة فيه عمدًا ومعلنة `false`. النتائج والإصدارات والتكلفة وحدود التحقق في Kit 01.

التفعيل المحلي وعلى سيرفر Evidrise مقفول. كود المصدر لم يُنشر، وبيانات أعمال LMS وطلاب النظامين
والبيع والصلاحيات السابقة لم تتغير. لا نعلن Kit 00 أو Kit 01 PASS قبل استيفاء بوابتهما.
