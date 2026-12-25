# هدف و معماری کل پروژه

این سند تصویر کلی پروژه است: هدف چیست، هر خواستهٔ تعریف پروژه کجا پیاده شده و اجزای سیستم چطور به هم وصل می‌شوند. جزئیات بیشتر در `design.md`، `undo-scenario.md` و `test-scenarios.md` آمده است.

## ۱. مشخصات پروژه (طبق تعریف درس)

| ویژگی | توضیحات |
|---|---|
| ردیف | ۱۷ |
| عنوان پروژه (فارسی) | هستهٔ پردازش کیف پول اعتباری |
| عنوان پروژه (انگلیسی) | Digital Wallet Ledger Engine |
| سرفصل | الگوهای طراحی، معماری نرم‌افزار |
| دامنهٔ پروژه | شارژ اعتبار، انتقال داخلی میان کاربران و گزارش تراکنش |
| خروجی مورد انتظار | نمودار کلاس، مستند الگوی فرمان و سناریوی لغو تراکنش |
| شرح کامل خروجی | مدل‌سازی تراکنش‌ها با الگوی فرمان همراه با سازوکار بازگردانی، تفکیک لایه‌های دامنه و ثبت تاریخچهٔ حسابرسی تراکنش‌ها |
| درجهٔ سختی | سخت |

## ۲. هدف پروژه

ساخت هستهٔ یک کیف پول اعتباری که سه کار را **درست و قابل پیگیری** انجام دهد:

1. **شارژ اعتبار**: افزودن اعتبار به کیف پول یک کاربر.
2. **انتقال داخلی**: انتقال اعتبار از کیف پول یک کاربر به کاربر دیگر، به‌صورت اتمیک (یا کامل انجام می‌شود یا هیچ اثری ندارد).
3. **گزارش تراکنش**: صورت‌حساب هر کیف پول با مانده پس از هر ردیف.

«درست» یعنی موجودی هرگز منفی نمی‌شود و مجموع ردیف‌های دفتر کل همیشه با موجودی برابر است. «قابل پیگیری» یعنی هیچ ردیفی حذف یا ویرایش نمی‌شود، هر تراکنش قابل لغو است و هر رویداد، حتی درخواست ردشده، در تاریخچهٔ حسابرسی می‌ماند.

هدف آموزشی پروژه این است که سه خواستهٔ درس به‌صورت قابل نمایش پیاده شوند: **الگوی فرمان با Undo**، **تفکیک لایه‌ها** و **تاریخچهٔ حسابرسی**.

## ۳. هر خروجی کجاست؟

| خواسته در تعریف پروژه | پیاده‌سازی یا مستند | محل |
|---|---|---|
| شارژ اعتبار | `ChargeCommand`، متد `WalletService.charge` | `wallet/domain/commands.py`، `wallet/application/services.py` |
| انتقال داخلی | `TransferCommand`، متد `WalletService.transfer` | همان فایل‌ها |
| گزارش تراکنش | `WalletService.get_statement` (مانده پس از هر ردیف) | `services.py`، صفحهٔ «صورت‌حساب» و `GET /wallets/<id>/statement/` |
| مدل‌سازی با الگوی فرمان | نقش‌های Command، ConcreteCommand، Receiver، Invoker، Client و History | `docs/design.md` بخش ۴ |
| سازوکار بازگردانی (Undo) | `command.undo()` و `CommandInvoker.undo()` با تراکنش جبرانی | `wallet/application/invoker.py` |
| تفکیک لایه‌های دامنه | چهار لایه + ریشهٔ ترکیب؛ دامنه و کاربرد بدون `import django` | `docs/design.md` بخش ۲ |
| تاریخچهٔ حسابرسی | جدول فقط‌افزودنی حسابرسی با ۵ نوع رویداد | `wallet/application/audit.py`، صفحهٔ «حسابرسی» |
| **خروجی:** نمودار کلاس | سه نمودار Mermaid | `docs/design.md` بخش ۳ |
| **خروجی:** مستند الگوی فرمان | جدول نقش‌ها، جریان اجرا و لغو، سریال‌پذیری فرمان | `docs/design.md` بخش ۴ |
| **خروجی:** سناریوی لغو تراکنش | مثال عددی، نمودار توالی، نمودار وضعیت، سناریوهای شکست | `docs/undo-scenario.md` |
| تست‌ها | ۳۸ تست خودکار با شناسه‌های T01 تا T38 | `docs/test-scenarios.md`، `wallet/tests/` |

## ۴. معماری کلی

پروژه چهار لایه (رابط، کاربرد، دامنه، زیرساخت) و یک ریشهٔ ترکیب دارد. فلش‌های ساده جریان فراخوانی هستند و خط‌چین‌ها پیاده‌سازی و اتصال را نشان می‌دهند؛ وابستگی کد همیشه به سمت دامنه و پورت‌هاست.

```mermaid
flowchart TB
  subgraph IF["Interface"]
    API["views.py - JSON API"]
    WEB["web_views.py - web pages"]
  end
  subgraph APP["Application"]
    SVC["WalletService (Facade)"]
    INV["CommandInvoker"]
    FAC["CommandFactory"]
    PORTS["ports.py - Repository, UnitOfWork"]
  end
  subgraph DOM["Domain (pure Python)"]
    CMD["Command, ChargeCommand, TransferCommand"]
    WAL["Wallet, TransactionRecord, LedgerEntry"]
  end
  subgraph INF["Infrastructure"]
    REPO["Django repositories, UnitOfWork"]
    DB[("PostgreSQL")]
  end
  COMP["composition.py - Composition Root"]

  API --> SVC
  WEB --> SVC
  SVC --> INV
  INV --> FAC
  INV --> PORTS
  FAC --> CMD
  CMD --> WAL
  REPO -. implements .-> PORTS
  REPO --> DB
  COMP -. builds and wires .-> REPO
  COMP -.-> SVC
```

**نکتهٔ کلیدی:** لایه‌های دامنه و کاربرد `import django` ندارند. لایهٔ کاربرد فقط «پورت‌ها» را می‌شناسد و Django آن‌ها را در لبهٔ سیستم پیاده می‌کند (اصل وارونگی وابستگی). به همین دلیل `test_domain.py` بدون پایگاه داده اجرا می‌شود.

## ۵. مدل دادهٔ ذخیره‌شده

```mermaid
erDiagram
  WALLET ||--o{ LEDGER_ENTRY : has
  TRANSACTION ||--o{ LEDGER_ENTRY : produces
  TRANSACTION ||..o{ AUDIT_LOG : "referenced by"

  WALLET {
    uuid id PK
    string owner
    decimal balance "CHECK balance >= 0"
  }
  TRANSACTION {
    uuid id PK
    string type "CHARGE or TRANSFER"
    json payload "serialized command"
    string actor
    string status "COMPLETED or REVERSED"
    datetime created_at
    datetime reversed_at
  }
  LEDGER_ENTRY {
    uuid transaction_id FK
    uuid wallet_id FK
    decimal delta
    string kind "POSTING or REVERSAL"
  }
  AUDIT_LOG {
    datetime timestamp
    string action
    string actor
    uuid transaction_id
    json details
  }
```

- `LEDGER_ENTRY` و `AUDIT_LOG` فقط‌افزودنی هستند (ORM اجازهٔ ویرایش و حذف نمی‌دهد).
- جدول تراکنش‌ها همان «تاریخچهٔ فرمان‌ها» است؛ ستون `payload` فرمان را سریال می‌کند تا هر تراکنش بعداً قابل لغو باشد.
- تنها ستون‌های قابل تغییر در تراکنش `status` و `reversed_at` هستند.

## ۶. جریان‌های اصلی

**اجرای فرمان (شارژ یا انتقال):**
`رابط` ← `WalletService` ← `CommandInvoker.execute` ← `CommandFactory.create` (بارگذاری و قفل کیف پول‌ها به ترتیب شناسه) ← `command.execute()` ← ذخیرهٔ موجودی‌ها، تراکنش، ردیف‌های `POSTING` و رویداد `COMMAND_EXECUTED`؛ همه در یک `UnitOfWork`.

**لغو تراکنش:**
`CommandInvoker.undo` ← خواندن تراکنش و `ensure_reversible()` ← بازسازی فرمان از `type` و `payload` ← `command.undo()` ← ردیف‌های `REVERSAL`، وضعیت `REVERSED` و رویداد `TRANSACTION_REVERSED`.

**درخواست ردشده:** تغییرات پول برگردانده می‌شود، ولی رویداد `COMMAND_REJECTED` یا `REVERSAL_REJECTED` در یک `UnitOfWork` جدا ثبت می‌شود تا از بین نرود.

## ۷. تصمیم‌های مهم و دلیل آن‌ها

| تصمیم | دلیل |
|---|---|
| لغو = تراکنش جبرانی، نه حذف | تاریخچه و گزارش همیشه کامل می‌ماند |
| فرمان به JSON سریال می‌شود | لغو ممکن است در درخواست یا پردازش دیگری بیاید؛ پشتهٔ Undo در حافظه کافی نیست |
| `Decimal` برای مبلغ | `float` خطای گردکردن دارد |
| قفل کیف پول‌ها به ترتیب شناسه | دو انتقال معکوس هم‌زمان به بن‌بست نمی‌خورند |
| `CheckConstraint` برای موجودی ≥ ۰ | علاوه بر دامنه، پایگاه داده هم از منفی شدن جلوگیری می‌کند |
| دو `UnitOfWork` برای درخواست ردشده | رد شدن، تغییر پول را برمی‌گرداند ولی حسابرسی باید بماند |
| `WalletService` به‌عنوان Facade | هر دو رابط (API و وب) بدون دانستن جزئیات از یک ورودی استفاده می‌کنند |

## ۸. رابط‌ها و استقرار

- **JSON API:** `views.py` و `urls.py` (جدول مسیرها در `README.md`).
- **رابط وب:** صفحه‌های «ثبت حساب»، «پنل کاربر»، «مدیریت»، «صورت‌حساب»، «جزئیات تراکنش» و «حسابرسی»؛ مبلغ‌ها به ریال و با جداکنندهٔ هزارگان.
- **نسخهٔ زنده:** `https://software.hamid-eslami.ir` (gunicorn پشت nginx؛ فایل‌های تنظیم در پوشهٔ `deploy/`).
- **اجرای محلی:** `python manage.py runserver` (راهنما در `run-guide.pdf`).

## ۹. محدودیت‌های شناخته‌شده

- ورود و احراز هویت وجود ندارد؛ نام عامل در API از سرصفحهٔ `X-Actor` می‌آید و در رابط وب «web»، نام صاحب حساب یا «admin» است.
- فقط یک واحد پول (ریال) و دو رقم اعشار.
- کلید یکتایی درخواست (Idempotency-Key) نیست؛ ارسال دوبارهٔ درخواست شارژ، دو تراکنش می‌سازد.
- لغو زنجیره‌ای تراکنش‌های وابسته پشتیبانی نمی‌شود؛ لغو شارژی که پولش خرج شده رد می‌شود.
- برای هم‌زمانی واقعی تست خودکار نوشته نشده است (قفل‌ها طراحی شده‌اند ولی با دو درخواست هم‌زمان آزمایش نشده‌اند).
