# سناریوهای تست

اجرا: `python manage.py test` (۳۸ تست، همگی موفق).

| فایل | نوع | وابسته به پایگاه داده |
|---|---|---|
| `wallet/tests/test_domain.py` | واحد (دامنه) | خیر |
| `wallet/tests/test_service.py` | یکپارچگی (کاربرد + ORM) | بله |
| `wallet/tests/test_api.py` | سرتاسری (HTTP) | بله |
| `wallet/tests/test_ui.py` | سرتاسری (صفحه‌های وب) | بله |

## الف) تست‌های دامنه (`test_domain.py`)

| # | سناریو | ورودی / پیش‌شرط | نتیجهٔ مورد انتظار | نام تست |
|---|---|---|---|---|
| T01 | مبلغ معتبر | `"10"`، `0.1`، `"12.34"` | تبدیل به Decimal با دو رقم اعشار | `TestAmountValidation.test_accepts_up_to_two_decimals` |
| T02 | مبلغ نامعتبر | `0`، `-5`، `abc`، خالی، `None`، `True`، `NaN`، `Infinity` | `InvalidAmount` | `TestAmountValidation.test_rejects_zero_negative_and_garbage` |
| T03 | بیش از دو رقم اعشار | `"1.001"` | `InvalidAmount` | `TestAmountValidation.test_rejects_more_than_two_decimals` |
| T04 | واریز | موجودی ۰، واریز ۲۵.۵۰ | موجودی ۲۵.۵۰ | `TestWallet.test_deposit_increases_balance` |
| T05 | برداشت | موجودی ۵۰، برداشت ۲۰ | موجودی ۳۰ | `TestWallet.test_withdraw_decreases_balance` |
| T06 | برداشت بیش از موجودی | موجودی ۱۰، برداشت ۱۰.۰۱ | `InsufficientFunds`، موجودی بدون تغییر | `TestWallet.test_withdraw_more_than_balance_fails_and_keeps_balance` |
| T07 | شارژ و لغو | موجودی ۵، شارژ ۱۰۰ و سپس `undo` | ۱۰۵ و سپس ۵؛ ورودی‌های `+100` و `-100` | `TestChargeCommand.test_execute_then_undo_restores_balance` |
| T08 | لغو شارژ خرج‌شده | شارژ ۱۰۰، برداشت ۸۰، `undo` | `InsufficientFunds`، موجودی ۲۰ | `TestChargeCommand.test_undo_fails_when_funds_already_spent` |
| T09 | اجرای انتقال | A=100، B=0، انتقال ۴۰ | A=60، B=40، دو ورودی دفتر کل | `TestTransferCommand.test_execute_moves_funds_and_returns_entries` |
| T10 | لغو انتقال | پس از T09، `undo` | A=100، B=0 | `TestTransferCommand.test_undo_restores_both_balances` |
| T11 | انتقال با موجودی ناکافی | A=100، انتقال ۱۰۰.۰۱ | `InsufficientFunds`؛ هیچ‌کدام تغییر نمی‌کنند | `TestTransferCommand.test_insufficient_funds_changes_nothing` |
| T12 | انتقال به خود | مبدأ = مقصد | `SameWalletTransfer` | `TestTransferCommand.test_same_wallet_is_rejected` |
| T13 | لغو انتقال خرج‌شده | پس از انتقال ۴۰، B ۳۰ برداشت می‌کند، `undo` | `InsufficientFunds`؛ A=60 و B=10 | `TestTransferCommand.test_undo_fails_when_target_spent_funds_and_changes_nothing` |
| T14 | سریال‌سازی فرمان | `to_payload` → JSON → `from_payload` | فرمان بازسازی‌شده همان اثر را دارد | `TestPayloadRoundTrip.test_transfer_payload_rebuilds_equivalent_command` |
| T15 | بارگذاری ناقص یا نامعتبر | payload بدون `wallet_id` یا با UUID اشتباه | `InvalidPayload` | `TestPayloadRoundTrip.test_missing_field_is_invalid_payload` |

## ب) تست‌های سرویس و پایگاه داده (`test_service.py`)

| # | سناریو | ورودی / پیش‌شرط | نتیجهٔ مورد انتظار | نام تست |
|---|---|---|---|---|
| T16 | شارژ | شارژ ۱۰۰ توسط `alice` | موجودی ۱۰۰؛ وضعیت `COMPLETED`؛ یک ورودی `POSTING`؛ رویداد `COMMAND_EXECUTED` با عامل `alice` | `TestExecute.test_charge_updates_balance_and_writes_ledger_and_audit` |
| T17 | انتقال | شارژ ۱۰۰، انتقال ۴۰ | A=60، B=40؛ دو ورودی دفتر کل (`-40` و `+40`) | `TestExecute.test_transfer_moves_funds_with_two_ledger_entries` |
| T18 | انتقال ردشده | A موجودی ندارد، انتقال ۵۰ | `InsufficientFunds`؛ بدون تراکنش و بدون ورودی دفتر کل؛ یک رویداد `COMMAND_REJECTED` | `TestExecute.test_rejected_command_is_audited_and_leaves_no_transaction` |
| T19 | مبلغ نامعتبر | شارژ `-5` | `InvalidAmount`؛ موجودی بدون تغییر | `TestExecute.test_invalid_amount_is_rejected` |
| T20 | کیف پول ناموجود | شارژ یا انتقال با شناسهٔ ناشناخته | `WalletNotFound` | `TestExecute.test_unknown_wallet_is_rejected` |
| T21 | **لغو موفق انتقال** | شارژ ۱۰۰، انتقال ۴۰، لغو | A=100، B=0؛ وضعیت `REVERSED` و `reversed_at` پر؛ ورودی‌ها `POSTING`×۲ و `REVERSAL`×۲؛ حسابرسی `COMMAND_EXECUTED` سپس `TRANSACTION_REVERSED` | `TestUndo.test_undo_transfer_restores_balances_and_appends_reversal` |
| T22 | لغو تکراری | لغو دوباره همان تراکنش | `TransactionAlreadyReversed`؛ موجودی‌ها بدون تغییر؛ آخرین رویداد `REVERSAL_REJECTED` | `TestUndo.test_undo_twice_is_rejected` |
| T23 | لغو شارژ خرج‌شده | شارژ ۱۰۰، انتقال ۸۰، لغو شارژ | `InsufficientFunds`؛ A=20؛ شارژ همچنان `COMPLETED`؛ رویدادهای `COMMAND_EXECUTED` و `REVERSAL_REJECTED` | `TestUndo.test_undo_charge_after_funds_spent_is_rejected_and_state_unchanged` |
| T24 | لغو تراکنش ناموجود | شناسهٔ تصادفی | `TransactionNotFound`؛ رویداد `REVERSAL_REJECTED` با خطای `transaction_not_found` | `TestUndo.test_unknown_transaction_undo_is_rejected` |
| T25 | ثابت دفتر کل | ترکیبی از شارژ، انتقال، لغو و یک انتقال ردشده | برای هر کیف پول، مجموع ورودی‌های دفتر کل برابر موجودی است | `TestLedgerAndReports.test_ledger_sum_equals_balance_after_mixed_operations` |
| T26 | گزارش تراکنش | شارژ ۱۰۰، انتقال ۴۰، لغو | سه ردیف `CHARGE`/`TRANSFER`/`TRANSFER` با مانده‌های `100`، `60` و `100` | `TestLedgerAndReports.test_statement_has_running_balance` |
| T27 | فیلتر حسابرسی | انتقال و لغو | با شناسهٔ تراکنش ۲ رویداد؛ بدون فیلتر همهٔ رویدادها | `TestLedgerAndReports.test_audit_trail_filter_by_transaction` |
| T28 | تغییرناپذیری حسابرسی | ویرایش یا حذف ردیف حسابرسی | `ImmutableRecordError`؛ ردیف دست‌نخورده | `TestLedgerAndReports.test_audit_log_is_append_only` |
| T29 | تغییرناپذیری دفتر کل | ویرایش یا حذف ورودی دفتر کل | `ImmutableRecordError` | `TestLedgerAndReports.test_ledger_entries_are_append_only` |

## پ) تست‌های API (`test_api.py`)

| # | سناریو | نتیجهٔ مورد انتظار | نام تست |
|---|---|---|---|
| T30 | جریان کامل: ساخت کیف پول، شارژ، انتقال، لغو، صورت‌حساب، جزئیات تراکنش، حسابرسی | کدهای 201/200؛ موجودی‌ها پس از لغو `100.00` و `0.00`؛ مانده‌های صورت‌حساب `100.00`، `60.00`، `100.00`؛ ۴ ورودی دفتر کل؛ رویدادهای حسابرسی با عامل‌های `tester` و `admin` | `TestApi.test_full_flow_charge_transfer_undo_statement` |
| T31 | کدهای خطا | مبلغ منفی یا ناقص ← 400؛ انتقال به خود ← 400؛ کیف پول یا تراکنش ناموجود ← 404؛ موجودی ناکافی ← 409؛ لغو تکراری ← 409 | `TestApi.test_error_statuses` |
| T32 | بدنهٔ JSON خراب | 400 با خطای `invalid_payload` | `TestApi.test_invalid_json_is_400` |

## ب۲) تست‌های رابط وب (`test_ui.py`)

| # | سناریو | نتیجهٔ مورد انتظار | نام تست |
|---|---|---|---|
| T33 | باز شدن صفحه‌ها | خانه، ثبت حساب، پنل، مدیریت و حسابرسی با کد 200 | `TestWebUi.test_pages_load` |
| T34 | جریان کامل با فرم‌ها | شارژ `1,000,000` و انتقال `۴۰۰,۰۰۰` (با جداکننده و رقم فارسی) ← مانده `600,000 ریال`؛ لغو از صفحهٔ مدیریت ← مانده `1,000,000 ریال`؛ لغو دوباره ← خطای `transaction_already_reversed` | `TestWebUi.test_charge_transfer_undo_through_forms` |
| T35 | درخواست‌های ردشده | موجودی ناکافی، مبلغ منفی و نام خالی ← بازگشت به صفحه با پیام خطای فارسی | `TestWebUi.test_rejected_requests_show_a_message` |
| T36 | پیام جعلی در نشانی | کد خطای ناشناخته در نشانی نمایش داده نمی‌شود؛ پیام عمومی نشان داده می‌شود | `TestWebUi.test_unknown_error_code_is_not_echoed` |
| T37 | محافظت CSRF | ارسال فرم بدون توکن ← 403 | `TestWebUi.test_forms_require_csrf_token` |
| T38 | فهرست مقصد انتقال | حساب مبدأ در فهرست مقصد نیست؛ اگر حساب دیگری وجود ندارد پیام «نیاز به حساب دیگر» و دکمهٔ غیرفعال نشان داده می‌شود و پس از ساخت حساب دوم فعال می‌شود | `TestWebUi.test_transfer_hides_own_wallet_and_needs_another_account` |

## ت) نکات دربارهٔ پوشش

- هم‌زمانی واقعی (دو درخواست هم‌زمان روی یک کیف پول) تست خودکار ندارد؛ روی PostgreSQL می‌توان آن را با چند ترد و `TransactionTestCase` آزمود.
- تست‌های دامنه (T01 تا T15) هیچ پایگاه داده‌ای نیاز ندارند و در کسری از ثانیه اجرا می‌شوند؛ این نتیجهٔ مستقیم تفکیک لایه‌هاست.
