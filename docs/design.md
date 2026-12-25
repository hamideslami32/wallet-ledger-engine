# طراحی سیستم

## ۱. دامنهٔ پروژه

سیستم سه کار انجام می‌دهد:

1. **شارژ اعتبار**: افزودن اعتبار به یک کیف پول.
2. **انتقال داخلی**: انتقال اعتبار از کیف پول یک کاربر به کیف پول کاربر دیگر.
3. **گزارش تراکنش**: صورت‌حساب هر کیف پول با مانده پس از هر ردیف.

علاوه بر آن، هر تراکنش قابل **لغو** است و هر رویداد مهم در **تاریخچهٔ حسابرسی** ثبت می‌شود.

## ۲. معماری لایه‌ای

| لایه | مسیر | مسئولیت | به چه چیزی وابسته است |
|---|---|---|---|
| دامنه (Domain) | `wallet/domain/` | قواعد کسب‌وکار: `Wallet`، فرمان‌ها، اعتبارسنجی مبلغ، استثناها | هیچ چیز (Python خالص) |
| کاربرد (Application) | `wallet/application/` | `CommandInvoker`، `CommandFactory`، `WalletService`، رابط‌های Repository و UnitOfWork | فقط دامنه |
| زیرساخت (Infrastructure) | `wallet/infrastructure/` | مدل‌های ORM (PostgreSQL)، پیاده‌سازی Repository و UnitOfWork | دامنه، کاربرد، Django |
| رابط (Interface) | `wallet/views.py`، `wallet/web_views.py`، `wallet/urls.py` | JSON API و صفحه‌های وب؛ هر دو فقط `WalletService` را صدا می‌زنند و استثنای دامنه را به کد HTTP یا پیام فارسی تبدیل می‌کنند | کاربرد، Django |
| ریشهٔ ترکیب | `wallet/composition.py` | تنها جایی که پیاده‌سازی‌های واقعی انتخاب می‌شوند | همهٔ لایه‌ها |

**قاعدهٔ وابستگی:** وابستگی‌ها فقط به سمت داخل (دامنه) است. دو پوشهٔ `domain` و `application` هیچ `import django` ندارند،
بنابراین قواعد کسب‌وکار بدون پایگاه داده و بدون وب‌سرور تست می‌شوند (`wallet/tests/test_domain.py`).
لایهٔ کاربرد فقط «رابط‌ها» (`ports.py`) را می‌شناسد و پیاده‌سازی آن‌ها را زیرساخت فراهم می‌کند (اصل وارونگی وابستگی).

## ۳. نمودار کلاس

برای خوانایی، نمودار کلاس در سه بخش آمده است. هر بخش یک موضوع دارد و مجموع آن‌ها همهٔ کلاس‌ها و رابطه‌های سامانه را پوشش می‌دهد. `CommandInvoker` و `CommandFactory` پیوند بخش‌ها هستند و به همین دلیل در بیش از یک نمودار تکرار شده‌اند.

### ۳.۱ الگوی فرمان

نقش‌های الگو در یک نگاه: `CommandFactory` فرمان را می‌سازد، `CommandInvoker` آن را اجرا یا لغو می‌کند، `ChargeCommand` و `TransferCommand` فرمان‌های مشخص هستند و `Wallet` گیرنده‌ای است که کار واقعی را انجام می‌دهد.

```mermaid
classDiagram
direction TB

class CommandFactory {
  +REGISTRY : dict
  +create(command_type, payload) Command
}
class CommandInvoker {
  +execute(command_type, payload, actor) TransactionRecord
  +undo(transaction_id, actor) TransactionRecord
}
class Command {
  <<abstract>>
  +TYPE : str
  +wallets() tuple
  +execute() list~LedgerEntry~
  +undo() list~LedgerEntry~
  +to_payload() dict
  +wallet_ids_from_payload(payload) list~UUID~
  +from_payload(payload, wallets) Command
}
class ChargeCommand {
  -wallet : Wallet
  -amount : Decimal
}
class TransferCommand {
  -source : Wallet
  -target : Wallet
  -amount : Decimal
}
class Wallet {
  +id : UUID
  +owner : str
  +balance : Decimal
  +open(owner) Wallet
  +deposit(amount)
  +withdraw(amount)
}
class LedgerEntry {
  <<value object>>
  +wallet_id : UUID
  +delta : Decimal
}

CommandInvoker --> CommandFactory
CommandFactory ..> Command : creates
CommandInvoker ..> Command : execute / undo
Command <|-- ChargeCommand
Command <|-- TransferCommand
ChargeCommand --> Wallet : receiver
TransferCommand --> Wallet : source and target
Command ..> LedgerEntry : returns
```

### ۳.۲ لایهٔ کاربرد

`WalletService` نمای ساده‌ای برای لایهٔ رابط است و کار را به `CommandInvoker` می‌سپارد. Invoker هر اجرا را در یک `TransactionRecord` ثبت می‌کند.

```mermaid
classDiagram
direction TB

class WalletService {
  +open_wallet(owner, actor) Wallet
  +charge(wallet_id, amount, actor) TransactionRecord
  +transfer(source_id, target_id, amount, actor) TransactionRecord
  +undo(transaction_id, actor) TransactionRecord
  +get_statement(wallet_id) Statement
  +get_transaction(transaction_id) TransactionDetail
  +get_audit_trail(transaction_id) list~AuditEvent~
}
class CommandInvoker {
  +execute(command_type, payload, actor) TransactionRecord
  +undo(transaction_id, actor) TransactionRecord
}
class CommandFactory {
  +REGISTRY : dict
  +create(command_type, payload) Command
}
class TransactionRecord {
  +id : UUID
  +type : str
  +payload : dict
  +actor : str
  +status : TransactionStatus
  +created_at : datetime
  +reversed_at : datetime
  +ensure_reversible()
  +mark_reversed()
}

WalletService --> CommandInvoker
CommandInvoker --> CommandFactory
CommandInvoker ..> TransactionRecord : records
```

### ۳.۳ پورت‌ها و پیاده‌سازی‌های زیرساخت

رابط‌های `<<interface>>` در لایهٔ کاربرد تعریف شده‌اند و Django آن‌ها را پیاده‌سازی می‌کند (اصل وارونگی وابستگی).

```mermaid
classDiagram
direction LR

class CommandInvoker
class CommandFactory
class UnitOfWork {
  <<interface>>
}
class WalletRepository {
  <<interface>>
  +get_for_update(wallet_id) Wallet
  +save(wallet)
}
class TransactionRepository {
  <<interface>>
  +add(record)
  +get_for_update(transaction_id) TransactionRecord
  +add_entries(transaction_id, entries, kind)
}
class AuditRepository {
  <<interface>>
  +append(action, actor, transaction_id, details)
  +list(transaction_id) list~AuditEvent~
}
class DjangoUnitOfWork
class DjangoWalletRepository
class DjangoTransactionRepository
class DjangoAuditRepository

CommandInvoker --> UnitOfWork
CommandInvoker --> WalletRepository
CommandInvoker --> TransactionRepository
CommandInvoker --> AuditRepository
CommandFactory --> WalletRepository
UnitOfWork <|.. DjangoUnitOfWork
WalletRepository <|.. DjangoWalletRepository
TransactionRepository <|.. DjangoTransactionRepository
AuditRepository <|.. DjangoAuditRepository
```

> برای گرفتن تصویر (PNG/PDF) هر نمودار، کد آن را در [mermaid.live](https://mermaid.live) قرار دهید و خروجی بگیرید.

## ۴. الگوی فرمان (Command Pattern)

### ۴.۱ نقش‌ها

| نقش در الگو | کلاس در پروژه | توضیح |
|---|---|---|
| Command | `Command` (`domain/commands.py`) | رابط انتزاعی با `execute()` و `undo()` |
| ConcreteCommand | `ChargeCommand`، `TransferCommand` | هر کدام می‌دانند چگونه اجرا و جبران شوند |
| Receiver | `Wallet` | کار واقعی (`deposit` و `withdraw`) را انجام می‌دهد |
| Invoker | `CommandInvoker` (`application/invoker.py`) | فرمان را اجرا می‌کند و تاریخچه و حسابرسی را ثبت می‌کند |
| Client | `CommandFactory` | فرمان را می‌سازد و گیرنده‌ها را به آن وصل می‌کند |
| History | `TransactionRecord` به‌همراه ورودی‌های دفتر کل | فرمان سریال‌شدهٔ اجراشده؛ پایه‌ای برای Undo |

### ۴.۲ جریان اجرا و لغو

- **اجرا:** `WalletService.charge/transfer` → `CommandInvoker.execute(type, payload, actor)` → `CommandFactory.create` (بارگذاری و قفل کیف پول‌ها) → `command.execute()` → ذخیرهٔ موجودی‌ها، `TransactionRecord`، ورودی‌های دفتر کل (نوع `POSTING`) و رویداد حسابرسی `COMMAND_EXECUTED`؛ همه در یک تراکنش پایگاه داده.
- **لغو:** `CommandInvoker.undo(transaction_id, actor)` → خواندن `TransactionRecord` → ساخت دوبارهٔ فرمان از `type` و `payload` → `command.undo()` → ثبت ورودی‌های جبرانی (نوع `REVERSAL`)، تغییر وضعیت به `REVERSED` و رویداد `TRANSACTION_REVERSED`.

### ۴.۳ چرا فرمان‌ها سریال‌پذیرند؟

در یک برنامهٔ وب، درخواست لغو معمولاً در درخواست یا حتی پردازش دیگری می‌رسد؛ پس پشتهٔ Undo درون حافظه کافی نیست.
هر فرمان با `to_payload()` به یک JSON کوچک تبدیل می‌شود، همراه با `type` در جدول تراکنش‌ها ذخیره می‌شود و `CommandFactory`
آن را دوباره می‌سازد. «تاریخچهٔ فرمان‌ها» در این پروژه همان جدول تراکنش‌هاست و برخلاف پشتهٔ حافظه، با راه‌اندازی مجدد از بین نمی‌رود.

### ۴.۴ اتمیک بودن اجرا و لغو

در هر دو `execute` و `undo`، اولین عملیاتی که می‌تواند شکست بخورد (`withdraw`) پیش از هر تغییری انجام می‌شود.
پس اگر فرمان خطا بدهد، هیچ موجودی‌ای تغییر نکرده است. علاوه بر آن، `CommandInvoker` همهٔ تغییرات پایگاه داده را در یک `UnitOfWork`
اجرا می‌کند و در صورت خطا همه را برمی‌گرداند.

## ۵. تصمیم‌های طراحی

1. **لغو یعنی تراکنش جبرانی، نه حذف.** هیچ ردیفی حذف یا ویرایش نمی‌شود. لغو، ورودی‌های `REVERSAL` را به دفتر کل اضافه می‌کند؛ بنابراین گزارش و حسابرسی همیشه کامل و قابل بازبینی می‌ماند.
2. **ثابت (Invariant) دفتر کل.** برای هر کیف پول، مجموع `delta` ورودی‌های دفتر کل برابر موجودی آن است و موجودی هرگز منفی نمی‌شود (در دامنه کنترل می‌شود و در پایگاه داده هم با `CheckConstraint` تضمین شده است). تست `test_ledger_sum_equals_balance_after_mixed_operations` این ثابت را بررسی می‌کند.
3. **حسابرسی درخواست‌های ردشده.** وقتی فرمانی رد می‌شود (مثلاً موجودی ناکافی)، تغییرات پول برگردانده می‌شود، ولی رویداد `COMMAND_REJECTED` یا `REVERSAL_REJECTED` در یک `UnitOfWork` جداگانه ثبت و تأیید (commit) می‌شود.
4. **دفتر کل و حسابرسی فقط-افزودنی.** `AppendOnlyModel` در سطح ORM `save` روی ردیف موجود، `delete` و `QuerySet.update/delete` را رد می‌کند. (در سیستم واقعی باید این محدودیت با دسترسی‌های پایگاه داده یا Trigger هم اعمال شود.)
5. **ترتیب ثابت قفل‌ها.** `CommandFactory` کیف پول‌ها را همیشه به ترتیب شناسه قفل می‌کند (`select_for_update`)، تا دو انتقال معکوس هم‌زمان (A→B و B→A) به بن‌بست نخورند.
6. **مبلغ با `Decimal`.** هرگز `float` برای پول استفاده نشده است؛ مبلغ باید مثبت، حداکثر دو رقم اعشار و کمتر از سقف تعریف‌شده باشد.
7. **خطاهای دامنه.** همهٔ تخلفات قواعد کسب‌وکار زیرکلاس `DomainError` با `code` پایدارند. تبدیل آن‌ها به کد HTTP فقط در لایهٔ رابط انجام می‌شود.

## ۶. اصول طراحی به‌کاررفته

| اصل | مثال در پروژه |
|---|---|
| SRP | `Wallet` فقط قاعدهٔ موجودی؛ `CommandInvoker` فقط اجرا و ثبت؛ `WalletService` فقط هماهنگی؛ Repositoryها فقط ذخیره‌سازی |
| OCP | فرمان جدید = یک کلاس جدید + یک خط در `CommandFactory.REGISTRY`، بدون تغییر در `CommandInvoker` |
| LSP | `ChargeCommand` و `TransferCommand` در هر جایی که `Command` انتظار می‌رود قابل جایگزینی‌اند |
| ISP | رابط‌های کوچک و جدا: `WalletRepository`، `TransactionRepository`، `AuditRepository`، `UnitOfWork` |
| DIP | `application` به `ports.py` وابسته است، نه به Django؛ پیاده‌سازی در `composition.py` تزریق می‌شود |

### الگوهای طراحی به‌کاررفته

| الگو | کلاس یا فایل | کاربرد در پروژه |
|---|---|---|
| Command | `Command`، `ChargeCommand`، `TransferCommand`، `CommandInvoker` | هر تراکنش یک شیء با `execute()` و `undo()` است (بخش ۴) |
| Factory (با جدول ثبت) | `CommandFactory.REGISTRY` | ساخت فرمان از روی `type` و `payload`، هم برای اجرای تازه و هم برای بازسازی هنگام لغو |
| Facade | `WalletService` | یک نمای ساده برای لایهٔ رابط؛ View‌ها از Invoker و Repositoryها خبر ندارند |
| Repository | `WalletRepository`، `TransactionRepository`، `AuditRepository` | جدا کردن منطق برنامه از نحوهٔ ذخیره‌سازی |
| Unit of Work | `UnitOfWork`، `DjangoUnitOfWork` | همهٔ تغییرات یک اجرا یا لغو با هم ثبت می‌شوند یا هیچ‌کدام |
| Ports and Adapters | `ports.py` (پورت‌ها)، `infrastructure/repositories.py` (آداپتورها) | لایهٔ کاربرد فقط رابط‌ها را می‌شناسد و Django در لبهٔ سیستم می‌ماند |
| Composition Root / تزریق وابستگی | `composition.py` | تنها جایی که پیاده‌سازی‌های واقعی ساخته و به هم وصل می‌شوند |
| Value Object | `LedgerEntry` و مبلغ `Decimal` اعتبارسنجی‌شده (`to_amount`) | مقدارهای تغییرناپذیر بدون هویت |

## ۷. افزودن فرمان جدید (مثلاً برداشت)

1. در `domain/commands.py` کلاس `WithdrawCommand(Command)` را با `TYPE = "WITHDRAW"` بنویسید (`execute`، `undo`، `to_payload`، `wallet_ids_from_payload`، `from_payload`).
2. آن را در `CommandFactory.REGISTRY` ثبت کنید.
3. یک متد در `WalletService` و یک مسیر در `views.py` (و در صورت نیاز یک فرم در `web_views.py`) اضافه کنید.

هیچ تغییری در `CommandInvoker`، دفتر کل، حسابرسی یا منطق لغو لازم نیست.

## ۸. محدودیت‌ها و توسعه‌های ممکن

- احراز هویت و سطح دسترسی پیاده‌سازی نشده است؛ نام عامل از سرصفحهٔ `X-Actor` خوانده می‌شود. در سیستم واقعی باید از کاربر احراز‌هویت‌شده گرفته شود و فقط نقش‌های مجاز بتوانند لغو کنند.
- پایگاه داده PostgreSQL است و `select_for_update` روی آن قفل ردیفی واقعی ایجاد می‌کند. با این حال تست خودکار برای دو درخواست هم‌زمان نوشته نشده است (فقط ترتیب ثابت قفل‌ها در طراحی رعایت شده).
- فقط یک واحد پول وجود دارد و کلید یکتایی درخواست (Idempotency-Key) برای جلوگیری از ثبت دوبارهٔ یک درخواست تکراری پیاده‌سازی نشده است.
- لغو تراکنشی که پول آن خرج شده است رد می‌شود (`insufficient_funds`)؛ لغو زنجیره‌ای تراکنش‌های وابسته پشتیبانی نمی‌شود.
