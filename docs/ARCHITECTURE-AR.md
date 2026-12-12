# الهندسة المعمارية — AI Trading Intelligence v0.1.0

## 1. نظرة عامة

Monolith معياري (Modular Monolith) بحدود وحدات واضحة تسمح بالفصل إلى خدمات لاحقًا عند الحاجة الحقيقية فقط — لا Microservices لمجرد الحداثة.

```mermaid
flowchart LR
  U[المتصفح<br/>Next.js RTL/LTR] -->|REST + JWT| API[FastAPI /api]
  U -.->|WebSocket| WS[قناة التحديثات]
  API --> AUTH[المصادقة والأدوار]
  API --> ORCH[منسّق دورة التداول]
  ORCH --> AG[الوكلاء الثمانية]
  AG --> MD[طبقة بيانات السوق]
  AG --> DE[محرك القرار Scoring]
  AG --> RE[محرك المخاطر المستقل]
  DE --> RE
  RE --> EX[وكيل التنفيذ]
  EX --> BA[Broker Adapter Layer]
  BA --> MOCK[Mock Broker]
  EX --> PT[Paper Trading Engine]
  PT --> DB[(Postgres / SQLite)]
  MD --> PROV[مزوّد SYNTHETIC<br/>أو CSV يقدمه المستخدم]
  API --> AUD[سجل التدقيق الإلحاقي]
  ORCH --> DB
```

**قاعدة معمارية صلبة:** مسار التنفيذ الوحيد هو `orchestrator → risk engine → execution agent → broker adapter`. لا يوجد أي Endpoint أو وكيل يصل إلى الوسيط مباشرة، ولا يوجد مسار يسمح بتجاوز محرك المخاطر.

## 2. الوحدات

| الوحدة | المسؤولية | الملفات |
|---|---|---|
| `app/api/routers` | عقود REST، المصادقة، الصلاحيات | `auth, plans, risk, brokers, market, signals, orders, portfolio, admin, ws` |
| `app/agents` | الوكلاء الثمانية، كل واحد يعيد نتيجة موحّدة قابلة للتدقيق | `market_intelligence, technical, fundamental, news_sentiment, opportunity, decision, execution` |
| `app/engines` | الحساب الحتمي: تقييم، مخاطر، حجم، تداول ورقي، مقاييس، منسّق | `scoring, risk, paper, metrics, indicators, orchestrator` |
| `app/marketdata` | طبقة مزوّدي البيانات مع حالة الترخيص والتأخير | `base, synthetic, csv_provider, registry` |
| `app/brokers` | واجهة الوسيط الموحّدة (12 عملية) + محاكاة كاملة | `base, mock, registry` |
| `app/models.py` | 25 جدولًا وعلاقاتها | — |
| `app/security.py` | PBKDF2، JWT، RBAC | — |
| `app/secretbox.py` | تشفير أسرار الوسطاء (Fernet) | — |
| `app/audit.py` | سجل تدقيق إلحاقي | — |
| `frontend/` | Next.js 14 + TypeScript + Tailwind، عربي RTL وإنجليزي LTR، وضع داكن | 10 صفحات موصولة بالـAPI |

## 3. تدفق دورة التداول (تسلسل)

```mermaid
sequenceDiagram
  participant UI as الواجهة
  participant O as المنسّق
  participant M as ذكاء السوق
  participant S as ماسح الفرص
  participant R as محرك المخاطر
  participant D as محرك القرار
  participant E as وكيل التنفيذ
  participant B as Mock Broker
  UI->>O: POST /api/cycles/run
  O->>M: قراءة السوق وحساب الحالة
  O->>S: فحص كل سهم (فني + أساسي + أخبار)
  S-->>O: مرشحون + أسباب الاستبعاد
  loop لكل مرشح
    O->>R: تقييم مخاطر (15 فحصًا)
    R-->>O: APPROVE / RESIZE / REJECT + الحجم
    O->>D: درجة مرجّحة وقرار
    D-->>O: BUY / WAIT / REJECT + تقرير
  end
  alt وضع آلي + مخاطر موافقة
    O->>E: تنفيذ الحجم المعتمد
    E->>B: place_order (client_order_id فريد)
    B-->>E: filled + slippage + fees
  end
  O->>O: متابعة المراكز (وقف/هدف) + لقطة محفظة + تدقيق
  O-->>UI: ملخص الدورة وتشغيلات الوكلاء
```

## 4. طبقة بيانات السوق

- واجهة `MarketDataProvider`: `universe / bars / quote / fundamentals / news / describe`.
- كل مزوّد يعلن: `license_status` (synthetic | licensed | user_supplied_file)، `delay_seconds`، و`is_synthetic`.
- المزوّد النشط افتراضيًا `synthetic`: سلاسل حتمية، موسومة في كل استجابة وفي الواجهة. مزوّد `csv` يقرأ ملفات تاريخية يقدمها العميل (مسؤولية الترخيص عليه).
- إضافة مزوّد مرخّص = صنف جديد + تسجيله، دون تغيير أي وكيل.

## 5. طبقة الوسطاء

واجهة موحّدة تضم: Connect Account، Account Verification، Fetch Balance، Fetch Portfolio، Fetch Open Positions، Fetch Order History، Place Order، Modify Order، Cancel Order، Fetch Executions، Sync Account.

- `MockBrokerAdapter` ينفّذها كاملة: رصيد، مراكز، أوامر، تنفيذات، إلغاء، تعديل، محاكاة فشل اتصال، و**منع تكرار الأوامر** عبر `client_order_id`.
- لا توجد أي واجهة مخترعة لوسيط حقيقي. إضافة وسيط فعلي تحتاج وثائق API رسمية وموافقة تكامل، وتُضاف كصنف جديد في `app/brokers`.
- بيانات الاعتماد تُشفَّر (Fernet) وتُخزَّن كمرجع فقط، مع إمكانية إبطال فوري (حذف السر). **لا يوجد عمود لكلمة مرور وسيط.**

## 6. قاعدة البيانات (25 جدولًا)

المجموعات: هوية وصلاحيات (`users`, `refresh_tokens`)، اشتراكات (`plans`, `subscriptions`)، مخاطر (`risk_profiles`, `strategy_configs`)، وسطاء (`broker_accounts`)، سوق (`instruments`, `price_bars`, `fundamental_snapshots`, `news_items`)، تشغيل (`cycle_runs`, `agent_runs`)، قرار (`signals`, `decisions`, `risk_assessments`)، تنفيذ (`orders`, `executions`, `positions`, `trades`)، محاسبة (`portfolio_snapshots`, `account_ledger`)، حوكمة (`audit_logs`, `system_settings`, `alerts`).

المخطط الكامل بالأعمدة والقيود مُولَّد من الكود: `docs/DB-SCHEMA.md`.

قرارات تصميمية:
- مفاتيح نصية بادئة (`usr_`, `sig_`, `ord_`…) لسهولة القراءة والتتبع.
- `is_paper` على كل صف مالي لتوضيح البيئة.
- `audit_logs` بلا أي مسار تعديل أو حذف في الـAPI (يُختبر آليًا).
- JSON للأوزان والفحوصات والمخرجات، لتبقى قابلة للتفتيش كما هي.

## 7. الـAPIs

45 مسارًا فعليًا (بما فيها الإدارة) + قناة WebSocket. القائمة الكاملة بالعقود: `docs/API.md`، والمصدر الحقيقي `GET /openapi.json`، وواجهة تفاعلية على `/docs`.

تصنيف سريع: مصادقة (6)، اشتراكات (3)، مخاطر (3)، وسطاء (5)، سوق (4)، دورات وإشارات (7)، أوامر (4)، محفظة (7)، إدارة (12)، صحة/بيانات (2).

## 8. الأمن التشغيلي

- أسرار البيئة من متغيرات (`ATI_*`)، ولا أسرار في الكود.
- `ATI_LIVE_TRADING_ENABLED=false` افتراضيًا، وأي محاولة لتفعيله من الـAPI تُرفض 403.
- حد معدل طلبات، رؤوس أمان، `x-request-id` لكل طلب.
- فصل البيئات: `ATI_ENV` (development/staging/production) + قاعدة بيانات مستقلة لكل بيئة.
- نسخ احتياطي: Postgres عبر `pg_dump` مجدول (موثّق في README)، وSQLite للملف المحلي.

## 9. التشغيل والنشر

`deploy/docker-compose.yml` يشغّل: Postgres 16، Redis 7، خدمة الـAPI (uvicorn)، وخدمة الواجهة (Next.js standalone). المتغيرات في `deploy/.env.example`. التوسع الأفقي للـAPI ممكن خلف موازن تحميل، مع نقل حد المعدل وبث WebSocket إلى Redis عند الحاجة.

## 10. القيود المعروفة

- مزوّد البيانات تجريبي: لا يمثل السوق السعودي الحقيقي.
- التنفيذ ورقي فقط؛ لا يوجد أي مسار لأمر حقيقي.
- WebSocket يبث من عملية واحدة (ذاكرة) — يحتاج Redis Pub/Sub عند تعدد النسخ.
- لا توجد هجرات Alembic بعد: الجداول تُنشأ من النماذج، والتغييرات المستقبلية تحتاج هجرات.
- لا بوابة دفع؛ الاشتراك سجل فقط.
