# واجهات المنصة (API) — العقود الفعلية

> مُولَّد من مواصفة OpenAPI للتطبيق نفسه، وليس من وثيقة منفصلة. المصدر الحقيقي: `GET /openapi.json`.

المسار الأساسي: `/api`. المصادقة: `Authorization: Bearer <access_token>` ما لم يُذكر خلاف ذلك.

| الطريقة | المسار | الوصف | الحماية |
|---|---|---|---|
| GET | `/api/admin/agents` | حالة الوكلاء وإحصاءاتهم | مدير فقط |
| GET | `/api/admin/audit` | سجل التدقيق (للقراءة فقط) | مدير فقط |
| POST | `/api/admin/kill-switch` | إيقاف التداول الآلي على مستوى المنصة | مدير فقط |
| GET | `/api/admin/orders` | كل الأوامر | مدير فقط |
| GET | `/api/admin/overview` | نظرة عامة للمنصة | مدير فقط |
| GET | `/api/admin/plans` | الخطط من جهة الإدارة | مدير فقط |
| PUT | `/api/admin/plans/{code}` | تعديل خطة | مدير فقط |
| GET | `/api/admin/settings` | إعدادات المنصة | مدير فقط |
| PUT | `/api/admin/settings` | إعدادات المنصة | مدير فقط |
| GET | `/api/admin/strategy` | أوزان محرك القرار | مدير فقط |
| PUT | `/api/admin/strategy` | أوزان محرك القرار | مدير فقط |
| GET | `/api/admin/users` | إدارة المستخدمين | مدير فقط |
| PATCH | `/api/admin/users/{user_id}` | تعديل دور/حالة مستخدم | مدير فقط |
| GET | `/api/agents/activity` | سجل نشاط الوكلاء (AI Activity Log) | يتطلب رمز دخول |
| GET | `/api/alerts` | التنبيهات | يتطلب رمز دخول |
| POST | `/api/auth/login` | تسجيل الدخول | عام |
| POST | `/api/auth/logout` | إبطال رمز التحديث | عام |
| GET | `/api/auth/me` | بيانات المستخدم الحالي | يتطلب رمز دخول |
| PATCH | `/api/auth/me` | بيانات المستخدم الحالي | يتطلب رمز دخول |
| POST | `/api/auth/refresh` | تحديث رمز الدخول | عام |
| POST | `/api/auth/register` | تسجيل مستخدم جديد | عام |
| GET | `/api/broker-accounts` | حسابات الوسيط المرتبطة | يتطلب رمز دخول |
| POST | `/api/broker-accounts` | حسابات الوسيط المرتبطة | يتطلب رمز دخول |
| DELETE | `/api/broker-accounts/{account_id}` | Revoke Account | يتطلب رمز دخول |
| POST | `/api/broker-accounts/{account_id}/sync` | Sync Account | يتطلب رمز دخول |
| GET | `/api/brokers` | الوسطاء المتاحون | عام |
| GET | `/api/cycles` | دورات التداول السابقة | يتطلب رمز دخول |
| POST | `/api/cycles/run` | تشغيل دورة تداول كاملة | متداول أو مدير |
| GET | `/api/cycles/{cycle_id}` | تفاصيل دورة وتشغيلات وكلائها | يتطلب رمز دخول |
| GET | `/api/dashboard` | لوحة تحكم العميل المجمّعة | يتطلب رمز دخول |
| GET | `/api/executions` | التنفيذات | يتطلب رمز دخول |
| GET | `/api/market/overview` | حالة السوق والقطاعات والنشاط | عام |
| GET | `/api/market/providers` | مزوّدو بيانات السوق وحالة ترخيصهم | عام |
| GET | `/api/market/symbols` | قائمة الأسهم مع أسعارها | عام |
| GET | `/api/market/symbols/{symbol}` | تفاصيل سهم: شموع، مؤشرات، أساسيات، أخبار | عام |
| GET | `/api/meta` | بيانات المنصة والأوضاع والإفصاحات | عام |
| GET | `/api/orders` | أوامري | متداول أو مدير |
| POST | `/api/orders` | أوامري | متداول أو مدير |
| POST | `/api/orders/{order_id}/cancel` | إلغاء أمر | يتطلب رمز دخول |
| GET | `/api/plans` | قائمة خطط الاشتراك | عام |
| GET | `/api/portfolio` | المحفظة وحقوق الملكية | يتطلب رمز دخول |
| GET | `/api/portfolio/performance` | مقاييس الأداء | يتطلب رمز دخول |
| GET | `/api/portfolio/positions` | المراكز والتركيز | يتطلب رمز دخول |
| POST | `/api/portfolio/positions/{symbol}/close` | إغلاق مركز | متداول أو مدير |
| GET | `/api/portfolio/snapshots` | لقطات حقوق الملكية | يتطلب رمز دخول |
| GET | `/api/portfolio/trades` | الصفقات المغلقة | يتطلب رمز دخول |
| GET | `/api/risk-profile` | ملف المخاطر للعميل | يتطلب رمز دخول |
| PUT | `/api/risk-profile` | ملف المخاطر للعميل | يتطلب رمز دخول |
| POST | `/api/risk-profile/kill-switch` | تفعيل/إلغاء مفتاح الطوارئ | يتطلب رمز دخول |
| GET | `/api/signals` | إشارات التداول مرتبة بالجودة | يتطلب رمز دخول |
| GET | `/api/signals/{signal_id}` | تفاصيل إشارة وقرارها ومخاطرها | يتطلب رمز دخول |
| POST | `/api/signals/{signal_id}/approve` | موافقة العميل وتنفيذ الصفقة | متداول أو مدير |
| POST | `/api/signals/{signal_id}/reject` | رفض الإشارة | يتطلب رمز دخول |
| GET | `/api/subscription` | اشتراكي الحالي | يتطلب رمز دخول |
| POST | `/api/subscription/change` | تغيير الخطة | يتطلب رمز دخول |
| GET | `/health` | فحص الصحة | عام |

## WebSocket

`ws://<host>/ws?token=<access_token>` — قناة تحديثات لحظية مقيدة بالمستخدم صاحب الرمز.

## رموز الأخطاء المستخدمة

| الرمز | المعنى |
|---|---|
| 400 | إدخال غير صالح |
| 401 | بلا رمز صالح |
| 403 | دور غير كافٍ أو إجراء مقفول بحكم التصميم |
| 404 | العنصر غير موجود أو لا يخص المستخدم |
| 409 | تعارض (أمر مكرر، رفض مخاطر، موافقة على إشارة مرفوضة) |
| 423 | التداول الآلي موقوف على مستوى المنصة |
| 429 | تجاوز حد الطلبات |
