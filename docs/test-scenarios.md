# Test Scenarios

Run: `python manage.py test` (37 tests, all passing).

| File | Kind | Needs a database |
|---|---|---|
| `wallet/tests/test_domain.py` | Unit (domain) | No |
| `wallet/tests/test_service.py` | Integration (application + ORM) | Yes |
| `wallet/tests/test_api.py` | End-to-end (HTTP) | Yes |
| `wallet/tests/test_ui.py` | End-to-end (web pages) | Yes |

## A) Domain tests (`test_domain.py`)

| # | Scenario | Input / precondition | Expected result | Test name |
|---|---|---|---|---|
| T01 | Valid amount | `"10"`, `0.1`, `"12.34"` | Converted to Decimal with two decimal places | `TestAmountValidation.test_accepts_up_to_two_decimals` |
| T02 | Invalid amount | `0`, `-5`, `abc`, empty, `None`, `True`, `NaN`, `Infinity` | `InvalidAmount` | `TestAmountValidation.test_rejects_zero_negative_and_garbage` |
| T03 | More than two decimal places | `"1.001"` | `InvalidAmount` | `TestAmountValidation.test_rejects_more_than_two_decimals` |
| T04 | Deposit | Balance 0, deposit 25.50 | Balance 25.50 | `TestWallet.test_deposit_increases_balance` |
| T05 | Withdraw | Balance 50, withdraw 20 | Balance 30 | `TestWallet.test_withdraw_decreases_balance` |
| T06 | Withdraw more than the balance | Balance 10, withdraw 10.01 | `InsufficientFunds`, balance unchanged | `TestWallet.test_withdraw_more_than_balance_fails_and_keeps_balance` |
| T07 | Charge and undo | Balance 5, charge 100 then `undo` | 105 then 5; entries `+100` and `-100` | `TestChargeCommand.test_execute_then_undo_restores_balance` |
| T08 | Undo a spent charge | Charge 100, withdraw 80, `undo` | `InsufficientFunds`, balance 20 | `TestChargeCommand.test_undo_fails_when_funds_already_spent` |
| T09 | Execute a transfer | A=100, B=0, transfer 40 | A=60, B=40, two ledger entries | `TestTransferCommand.test_execute_moves_funds_and_returns_entries` |
| T10 | Undo a transfer | After T09, `undo` | A=100, B=0 | `TestTransferCommand.test_undo_restores_both_balances` |
| T11 | Transfer with insufficient funds | A=100, transfer 100.01 | `InsufficientFunds`; neither wallet changes | `TestTransferCommand.test_insufficient_funds_changes_nothing` |
| T12 | Transfer to self | Source = target | `SameWalletTransfer` | `TestTransferCommand.test_same_wallet_is_rejected` |
| T13 | Undo a spent transfer | After transferring 40, B withdraws 30, `undo` | `InsufficientFunds`; A=60 and B=10 | `TestTransferCommand.test_undo_fails_when_target_spent_funds_and_changes_nothing` |
| T14 | Command serialization | `to_payload` → JSON → `from_payload` | The rebuilt command has the same effect | `TestPayloadRoundTrip.test_transfer_payload_rebuilds_equivalent_command` |
| T15 | Incomplete or invalid payload | Payload without `wallet_id` or with a bad UUID | `InvalidPayload` | `TestPayloadRoundTrip.test_missing_field_is_invalid_payload` |

## B) Service and database tests (`test_service.py`)

| # | Scenario | Input / precondition | Expected result | Test name |
|---|---|---|---|---|
| T16 | Charge | Charge 100 by `alice` | Balance 100; status `COMPLETED`; one `POSTING` entry; `COMMAND_EXECUTED` event with actor `alice` | `TestExecute.test_charge_updates_balance_and_writes_ledger_and_audit` |
| T17 | Transfer | Charge 100, transfer 40 | A=60, B=40; two ledger entries (`-40` and `+40`) | `TestExecute.test_transfer_moves_funds_with_two_ledger_entries` |
| T18 | Rejected transfer | A has no balance, transfer 50 | `InsufficientFunds`; no transaction and no ledger entry; one `COMMAND_REJECTED` event | `TestExecute.test_rejected_command_is_audited_and_leaves_no_transaction` |
| T19 | Invalid amount | Charge `-5` | `InvalidAmount`; balance unchanged | `TestExecute.test_invalid_amount_is_rejected` |
| T20 | Missing wallet | Charge or transfer with an unknown id | `WalletNotFound` | `TestExecute.test_unknown_wallet_is_rejected` |
| T21 | **Successful transfer undo** | Charge 100, transfer 40, undo | A=100, B=0; status `REVERSED` and `reversed_at` set; entries `POSTING`×2 and `REVERSAL`×2; audit `COMMAND_EXECUTED` then `TRANSACTION_REVERSED` | `TestUndo.test_undo_transfer_restores_balances_and_appends_reversal` |
| T22 | Repeated undo | Undo the same transaction again | `TransactionAlreadyReversed`; balances unchanged; last event `REVERSAL_REJECTED` | `TestUndo.test_undo_twice_is_rejected` |
| T23 | Undo a spent charge | Charge 100, transfer 80, undo the charge | `InsufficientFunds`; A=20; the charge stays `COMPLETED`; events `COMMAND_EXECUTED` and `REVERSAL_REJECTED` | `TestUndo.test_undo_charge_after_funds_spent_is_rejected_and_state_unchanged` |
| T24 | Undo a missing transaction | Random id | `TransactionNotFound`; `REVERSAL_REJECTED` event with error `transaction_not_found` | `TestUndo.test_unknown_transaction_undo_is_rejected` |
| T25 | Ledger invariant | Mix of charge, transfer, undo and one rejected transfer | For every wallet, the sum of ledger entries equals the balance | `TestLedgerAndReports.test_ledger_sum_equals_balance_after_mixed_operations` |
| T26 | Transaction report | Charge 100, transfer 40, undo | Three rows `CHARGE`/`TRANSFER`/`TRANSFER` with balances `100`, `60` and `100` | `TestLedgerAndReports.test_statement_has_running_balance` |
| T27 | Audit filter | Transfer and undo | Two events with the transaction id; all events without a filter | `TestLedgerAndReports.test_audit_trail_filter_by_transaction` |
| T28 | Audit immutability | Edit or delete an audit row | `ImmutableRecordError`; the row is unchanged | `TestLedgerAndReports.test_audit_log_is_append_only` |
| T29 | Ledger immutability | Edit or delete a ledger entry | `ImmutableRecordError` | `TestLedgerAndReports.test_ledger_entries_are_append_only` |

## C) API tests (`test_api.py`)

| # | Scenario | Expected result | Test name |
|---|---|---|---|
| T30 | Full flow: create wallet, charge, transfer, undo, statement, transaction details, audit | Status 201/200; balances after undo `100.00` and `0.00`; statement balances `100.00`, `60.00`, `100.00`; 4 ledger entries; audit events with actors `tester` and `admin` | `TestApi.test_full_flow_charge_transfer_undo_statement` |
| T31 | Error codes | Negative or incomplete amount → 400; transfer to self → 400; missing wallet or transaction → 404; insufficient funds → 409; repeated undo → 409 | `TestApi.test_error_statuses` |
| T32 | Broken JSON body | 400 with error `invalid_payload` | `TestApi.test_invalid_json_is_400` |

## D) Web UI tests (`test_ui.py`)

| # | Scenario | Expected result | Test name |
|---|---|---|---|
| T33 | Pages load | Home, register, panel, manage and audit return 200 | `TestWebUi.test_pages_load` |
| T34 | Full flow through the forms | Charge `1,000,000` and transfer `۴۰۰,۰۰۰` (thousands separators and Persian digits) → balance `600,000 ریال`; undo from Manage → balance `1,000,000 ریال`; second undo → `transaction_already_reversed` | `TestWebUi.test_charge_transfer_undo_through_forms` |
| T35 | Rejected requests | Insufficient funds, negative amount and empty name → back to the page with a Persian error message | `TestWebUi.test_rejected_requests_show_a_message` |
| T36 | Fake message in the URL | An unknown error code in the URL is not echoed; a generic message is shown | `TestWebUi.test_unknown_error_code_is_not_echoed` |
| T37 | CSRF protection | Form post without a token → 403 | `TestWebUi.test_forms_require_csrf_token` |

## E) Coverage notes

- Real concurrency (two requests at the same time on one wallet) cannot be tested with SQLite; with PostgreSQL it can be tested with threads or `TransactionTestCase`.
- Domain tests (T01 to T15) need no database and run in a fraction of a second; this is a direct result of the layer split.
