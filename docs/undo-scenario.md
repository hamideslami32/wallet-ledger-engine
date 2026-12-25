# سناریوی لغو تراکنش

## ۱. سناریوی اصلی: لغو یک انتقال

همین سناریو با `python manage.py demo_scenario` قابل اجراست.

| گام | عملیات | موجودی Alice | موجودی Bob | دفتر کل | تاریخچهٔ حسابرسی |
|---|---|---|---|---|---|
| ۱ | ساخت دو کیف پول | 0.00 | 0.00 | — | `WALLET_OPENED` × ۲ |
| ۲ | شارژ ۱۰۰.۰۰ برای Alice | 100.00 | 0.00 | `+100 (Alice, POSTING)` | `COMMAND_EXECUTED` (CHARGE) |
| ۳ | انتقال ۴۰.۰۰ از Alice به Bob | 60.00 | 40.00 | `-40 (Alice, POSTING)`، `+40 (Bob, POSTING)` | `COMMAND_EXECUTED` (TRANSFER) |
| ۴ | **لغو انتقال** | 100.00 | 0.00 | `-40 (Bob, REVERSAL)`، `+40 (Alice, REVERSAL)` | `TRANSACTION_REVERSED` |

پس از گام ۴ وضعیت تراکنش انتقال `REVERSED` است و `reversed_at` مقدار دارد. هیچ ردیفی حذف نشده است؛ صورت‌حساب Alice چنین است:

| نوع | ردیف | مبلغ | مانده |
|---|---|---|---|
| CHARGE | POSTING | +100.00 | 100.00 |
| TRANSFER | POSTING | -40.00 | 60.00 |
| TRANSFER | REVERSAL | +40.00 | 100.00 |

## ۲. نمودار توالی

```mermaid
sequenceDiagram
    actor Admin
    participant API as views.undo
    participant Svc as WalletService
    participant Inv as CommandInvoker
    participant Fac as CommandFactory
    participant Cmd as TransferCommand
    participant DB as Repositories

    Admin->>API: POST /transactions/{id}/undo/
    API->>Svc: undo(id, actor)
    Svc->>Inv: undo(id, actor)
    Inv->>DB: begin atomic, get_for_update(transaction)
    DB-->>Inv: TransactionRecord (COMPLETED)
    Inv->>Fac: create(type, payload)
    Fac->>DB: get_for_update(wallets) in id order
    Fac-->>Inv: TransferCommand
    Inv->>Cmd: undo()
    Cmd-->>Inv: reversal LedgerEntries
    Inv->>DB: save wallets, add_entries(REVERSAL)
    Inv->>DB: status = REVERSED, audit TRANSACTION_REVERSED
    Inv->>DB: commit
    Inv-->>API: TransactionRecord (REVERSED)
    API-->>Admin: 200 OK
```

## ۳. نمودار وضعیت تراکنش

```mermaid
stateDiagram-v2
    direction LR
    [*] --> COMPLETED : execute()
    COMPLETED --> REVERSED : undo() succeeds
    COMPLETED --> COMPLETED : undo() rejected
    REVERSED --> REVERSED : undo() rejected
```

یک تراکنش فقط یک بار لغو می‌شود و `REVERSED` وضعیت نهایی است.

## ۴. قواعد لغو

1. فقط تراکنش با وضعیت `COMPLETED` قابل لغو است.
2. لغو، عمل معکوس همان فرمان را روی همان مبلغ و همان کیف پول‌ها اجرا می‌کند.
3. لغو باید همهٔ قواعد موجودی را رعایت کند: موجودی هیچ کیف پولی منفی نمی‌شود.
4. لغو یا کاملاً انجام می‌شود یا هیچ اثری ندارد (اتمیک).
5. نتیجهٔ لغو، چه موفق چه ردشده، در تاریخچهٔ حسابرسی ثبت می‌شود.

## ۵. سناریوهای شکست

| وضعیت | نتیجه | کد خطا / HTTP | اثر بر داده‌ها | حسابرسی |
|---|---|---|---|---|
| لغو دوبارهٔ همان تراکنش | رد | `transaction_already_reversed` / 409 | بدون تغییر | `REVERSAL_REJECTED` |
| لغو شارژی که اعتبار آن خرج شده (مثلاً شارژ ۱۰۰ و سپس انتقال ۸۰) | رد | `insufficient_funds` / 409 | بدون تغییر؛ تراکنش `COMPLETED` می‌ماند | `REVERSAL_REJECTED` |
| لغو انتقالی که مقصد پول را خرج کرده | رد | `insufficient_funds` / 409 | بدون تغییر در هر دو کیف پول | `REVERSAL_REJECTED` |
| شناسهٔ تراکنش ناموجود | رد | `transaction_not_found` / 404 | بدون تغییر | `REVERSAL_REJECTED` (بدون شناسهٔ تراکنش) |
| شناسهٔ نامعتبر | رد | `invalid_payload` / 400 | بدون تغییر | `REVERSAL_REJECTED` |

### نمونهٔ خروجی شکست

Alice ۱۰۰ شارژ کرده و ۸۰ به Bob داده است؛ حالا لغو شارژ ممکن نیست چون Alice فقط ۲۰ دارد:

```
7. undo of the charge rejected: insufficient_funds (credit already spent)
   balances unchanged    alice=20.00  bob=80.00
```

برای حل این وضعیت باید ابتدا انتقال لغو شود (اگر Bob هنوز پول را دارد) و سپس شارژ.
