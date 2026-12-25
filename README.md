# Digital Wallet Ledger Engine — هستهٔ پردازش کیف پول اعتباری

پروژهٔ درس **اصول طراحی نرم‌افزار** (ردیف ۱۷) — پیاده‌سازی با **Python / Django**.

هستهٔ یک کیف پول اعتباری با سه قابلیت: **شارژ اعتبار**، **انتقال داخلی بین کاربران** و **گزارش تراکنش‌ها**.
تراکنش‌ها با **الگوی فرمان (Command)** مدل شده‌اند و هر تراکنش قابل **لغو (Undo)** است.
هر عملیات در **دفتر کل (Ledger)** و **تاریخچهٔ حسابرسی (Audit Log)** ثبت می‌شود.

برای شروع: گزارش کوتاه پروژه در `docs/report.pdf` و راهنمای کوتاه اجرا در `docs/run-guide.pdf` است. توضیحات کامل‌تر در `docs/Wallet-Ledger-Engine-Documentation.pdf` آمده است.

نسخهٔ زندهٔ رابط وب: **https://software.hamid-eslami.ir** (دمو بدون ورود؛ همان کد همین پروژه).

## ساختار پروژه

```
wallet_ledger_engine/
├── manage.py
├── config/                       تنظیمات Django
├── wallet/
│   ├── domain/                   لایهٔ دامنه (Python خالص، بدون Django)
│   │   ├── entities.py           Wallet، TransactionRecord
│   │   ├── commands.py           Command، ChargeCommand، TransferCommand
│   │   ├── value_objects.py      to_amount، LedgerEntry
│   │   └── exceptions.py
│   ├── application/              لایهٔ کاربرد
│   │   ├── invoker.py            CommandInvoker (اجرا، لغو، تاریخچه، حسابرسی)
│   │   ├── command_factory.py    CommandFactory
│   │   ├── services.py           WalletService (نمای ساده برای لایهٔ رابط)
│   │   ├── ports.py              رابط‌های Repository و UnitOfWork
│   │   ├── audit.py              انواع رویدادهای حسابرسی (AuditAction)
│   │   └── dto.py
│   ├── infrastructure/           پیاده‌سازی با Django ORM (PostgreSQL)
│   │   ├── orm_models.py         مدل‌های پایگاه داده (دفتر کل و حسابرسی فقط-افزودنی)
│   │   └── repositories.py
│   ├── composition.py            اتصال پیاده‌سازی‌ها (Composition Root)
│   ├── views.py / urls.py        لایهٔ رابط (JSON API)
│   ├── web_views.py              لایهٔ رابط (صفحه‌های وب، روی همان WalletService)
│   ├── web_present.py            برچسب‌ها و پیام‌های فارسی صفحه‌های وب
│   ├── templates/ ، static/      قالب‌های HTML، CSS و فونت
│   ├── management/commands/demo_scenario.py
│   └── tests/                    ۳۸ تست
├── deploy/                       فایل‌های nginx و systemd نسخهٔ زنده
├── scripts/
│   ├── api_demo.py               آزمایش خودکار API روی سرور در حال اجرا
│   └── build_pdf/                ساخت دوبارهٔ PDF مستندات از روی فایل‌های Markdown
└── docs/
    ├── report.pdf                گزارش کوتاه پروژه
    ├── run-guide.pdf             راهنمای کوتاه اجرا
    ├── architecture-and-goals.md هدف، نگاشت به تعریف پروژه و معماری کل
    ├── design.md                 معماری، نمودار کلاس، الگوی فرمان
    ├── undo-scenario.md          سناریوی لغو تراکنش
    ├── test-scenarios.md         سناریوهای تست
    └── Wallet-Ledger-Engine-Documentation.pdf   همهٔ مستندات در یک فایل PDF
```

## نحوهٔ اجرا

### پیش‌نیازها

- **Python ۳.۱۰ یا بالاتر** (روی ۳.۱۲ و ۳.۱۳ آزمایش شده). بررسی نسخه: `python --version` (در ویندوز `py --version`).
- **pip** (همراه Python نصب می‌شود).
- **PostgreSQL** باید نصب و روشن باشد. یک بار کاربر و پایگاه داده را بسازید (مقادیر پیش‌فرض با `config/settings.py` یکی است):

```bash
createuser -P wallet
createdb -O wallet wallet_ledger
```

گذرواژهٔ پیش‌فرض در `config/settings.py` برابر `wallet` است. کاربر `wallet` باید اجازهٔ ساخت پایگاه داده داشته باشد، چون `python manage.py test` یک پایگاه داده موقت برای تست می‌سازد (در صورت نیاز: `ALTER USER wallet CREATEDB;`).
برای مقادیر دیگر، متغیرهای `POSTGRES_DB`، `POSTGRES_USER`، `POSTGRES_PASSWORD`، `POSTGRES_HOST` و `POSTGRES_PORT` را تنظیم کنید یا در فایل `.env` بنویسید.
- وابستگی‌ها در `requirements.txt` آمده‌اند: **Django**، **psycopg** (درایور PostgreSQL)، **whitenoise** (فایل‌های CSS و فونت) و **gunicorn** (فقط برای سرور واقعی).

### گام ۱ — ساخت محیط مجازی و نصب وابستگی‌ها

داخل پوشهٔ `wallet_ledger_engine` این دستورها را بزنید.

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

اگر PowerShell اجرای اسکریپت را مسدود کرد، یک بار این دستور را بزنید و دوباره فعال‌سازی کنید:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
در **CMD** به‌جای فعال‌سازی بالا از `.venv\Scripts\activate.bat` استفاده کنید.

پس از فعال‌سازی، ابتدای خط فرمان `(.venv)` نمایش داده می‌شود.

### گام ۲ — ساخت جدول‌های پایگاه داده

PostgreSQL باید روشن باشد و پایگاه داده `wallet_ledger` وجود داشته باشد. سپس:

```bash
python manage.py migrate
```

### گام ۳ — اجرای تست‌ها

```bash
python manage.py test
```

خروجی درست:

```
Found 38 test(s).
Creating test database for alias 'default'...
System check identified no issues (0 silenced).
......................................
----------------------------------------------------------------------
Ran 38 tests in 0.2s

OK
```

### گام ۴ — اجرای سناریوی نمایشی

```bash
python manage.py demo_scenario
```

این دستور شارژ، انتقال، لغو، لغوِ ردشده، صورت‌حساب و تاریخچهٔ حسابرسی را پشت‌سرهم اجرا می‌کند و خروجی آن چنین است:

```
1. wallets opened                              alice=    0.00  bob=    0.00
2. alice charged 100.00                        alice=  100.00  bob=    0.00
3. alice -> bob 40.00                          alice=   60.00  bob=   40.00
4. transfer undone (reversal entries)          alice=  100.00  bob=    0.00
5. second undo rejected: transaction_already_reversed
6. alice -> bob 80.00                          alice=   20.00  bob=   80.00
7. undo of the charge rejected: insufficient_funds (credit already spent)
   balances unchanged                          alice=   20.00  bob=   80.00
```

(در ادامهٔ خروجی، صورت‌حساب Alice و تاریخچهٔ حسابرسی تراکنش لغوشده هم چاپ می‌شود.)

### گام ۵ — اجرای سرور (رابط وب و API)

```bash
python manage.py runserver
```

وقتی این پیام را دیدید سرور آماده است:

```
Starting development server at http://127.0.0.1:8000/
Quit the server with CONTROL-C.
```

- باز کردن `http://127.0.0.1:8000/` رابط وب را نشان می‌دهد: «ثبت حساب»، «پنل کاربر» (شارژ، انتقال، صورت‌حساب) و «مدیریت» (همهٔ تراکنش‌ها، لغو، حسابرسی). مبلغ‌ها به ریال و با جداکنندهٔ هزارگان نمایش داده می‌شوند. مسیرهای API در بخش بعد آمده است.
- برای تغییر درگاه: `python manage.py runserver 8080`.
- برای آزمایش خودکار API روی همهٔ سیستم‌ها، در ترمینال دوم `python scripts/api_demo.py` را بزنید (کیف پول می‌سازد، شارژ و انتقال و لغو را امتحان می‌کند و گزارش‌ها را چاپ می‌کند).
- برای توقف سرور: `Ctrl + C`.
- برای شروع از صفر: سرور را متوقف کنید، پایگاه داده `wallet_ledger` را حذف و دوباره بسازید (`dropdb wallet_ledger && createdb -O wallet wallet_ledger`) و دوباره `migrate` بزنید.

### رفع اشکال

| پیام یا مشکل | علت و راه‌حل |
|---|---|
| `python: command not found` | به‌جای `python` از `python3` (لینوکس و مک) یا `py` (ویندوز) استفاده کنید |
| `No module named 'django'` | محیط مجازی فعال نیست یا `pip install -r requirements.txt` اجرا نشده است |
| `no such table: wallet_wallet` یا `relation "wallet_wallet" does not exist` | دستور `python manage.py migrate` اجرا نشده است |
| `connection refused` یا `password authentication failed` | PostgreSQL روشن نیست یا `POSTGRES_*` با پایگاه داده محلی یکی نیست |
| `permission denied to create database` (هنگام تست) | `ALTER USER wallet CREATEDB;` را در `psql` اجرا کنید |
| `Error: That port is already in use` | درگاه دیگری بدهید: `python manage.py runserver 8080` |
| `You have 1 unapplied migration(s)` | دستور `python manage.py migrate` را بزنید |
| صفحهٔ دمو باز نمی‌شود | سرور را با `python manage.py runserver` روشن کنید و `http://127.0.0.1:8000/` را باز کنید |

## ساخت دوبارهٔ PDF مستندات

PDF اصلی از روی `docs/design.md`، `docs/undo-scenario.md`، `docs/test-scenarios.md` و بخش «نحوهٔ اجرا» همین فایل ساخته می‌شود؛ گزارش و راهنمای کوتاه از روی `scripts/build_pdf/short/`. پس از تغییر این فایل‌ها، هر سه PDF را با یک دستور دوباره بسازید. نیازمند Node.js و Google Chrome است:

```bash
cd scripts/build_pdf
npm install
node build.mjs
```

## API

سرصفحهٔ اختیاری `X-Actor` نام عامل عملیات را برای حسابرسی تعیین می‌کند.

| متد | مسیر | بدنه | توضیح |
|---|---|---|---|
| POST | `/wallets/` | `{"owner": "alice"}` | ساخت کیف پول |
| GET | `/wallets/<id>/` | | موجودی |
| POST | `/wallets/<id>/charge/` | `{"amount": "100.00"}` | شارژ اعتبار |
| POST | `/transfers/` | `{"source": "<id>", "target": "<id>", "amount": "40.00"}` | انتقال داخلی |
| POST | `/transactions/<id>/undo/` | | لغو تراکنش |
| GET | `/transactions/<id>/` | | جزئیات تراکنش و ورودی‌های دفتر کل |
| GET | `/wallets/<id>/statement/` | | گزارش تراکنش‌ها با مانده پس از هر ردیف |
| GET | `/audit/?transaction=<id>` | | تاریخچهٔ حسابرسی (فیلتر اختیاری) |

```bash
curl -X POST localhost:8000/wallets/ -d '{"owner":"alice"}' -H 'Content-Type: application/json'
curl -X POST localhost:8000/wallets/<ALICE_ID>/charge/ -d '{"amount":"100.00"}' -H 'Content-Type: application/json' -H 'X-Actor: alice'
curl -X POST localhost:8000/transactions/<TX_ID>/undo/ -H 'X-Actor: admin'
```

کدهای خطا: `400` ورودی نامعتبر، `404` کیف پول یا تراکنش یافت نشد، `409` موجودی ناکافی یا لغو تکراری.

## نگاشت به خروجی‌های درخواستی

| خروجی | محل |
|---|---|
| نمودار کلاس | `docs/design.md` بخش ۳ |
| مستند الگوی فرمان | `docs/design.md` بخش ۴ |
| سناریوی لغو تراکنش | `docs/undo-scenario.md` |
| مدل‌سازی با الگوی فرمان و بازگردانی | `wallet/domain/commands.py`، `wallet/application/invoker.py` |
| تفکیک لایه‌های دامنه | بخش ۲ در `docs/design.md` |
| ثبت تاریخچهٔ حسابرسی | `AuditLogModel` و `CommandInvoker` |
| سناریوهای تست | `docs/test-scenarios.md` و پوشهٔ `wallet/tests/` |
