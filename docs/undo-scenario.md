# Transaction Undo Scenario

## 1. Main scenario: undoing a transfer

The same scenario can be run with `python manage.py demo_scenario`.

| Step | Operation | Alice's balance | Bob's balance | Ledger | Audit history |
|---|---|---|---|---|---|
| 1 | Create two wallets | 0.00 | 0.00 | — | `WALLET_OPENED` × 2 |
| 2 | Charge Alice 100.00 | 100.00 | 0.00 | `+100 (Alice, POSTING)` | `COMMAND_EXECUTED` (CHARGE) |
| 3 | Transfer 40.00 from Alice to Bob | 60.00 | 40.00 | `-40 (Alice, POSTING)`, `+40 (Bob, POSTING)` | `COMMAND_EXECUTED` (TRANSFER) |
| 4 | **Undo the transfer** | 100.00 | 0.00 | `-40 (Bob, REVERSAL)`, `+40 (Alice, REVERSAL)` | `TRANSACTION_REVERSED` |

After step 4 the transfer's status is `REVERSED` and `reversed_at` is set. No row has been deleted; Alice's statement looks like this:

| Type | Entry | Amount | Balance |
|---|---|---|---|
| CHARGE | POSTING | +100.00 | 100.00 |
| TRANSFER | POSTING | -40.00 | 60.00 |
| TRANSFER | REVERSAL | +40.00 | 100.00 |

## 2. Sequence diagram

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

## 3. Transaction state diagram

```mermaid
stateDiagram-v2
    direction LR
    [*] --> COMPLETED : execute()
    COMPLETED --> REVERSED : undo() succeeds
    COMPLETED --> COMPLETED : undo() rejected
    REVERSED --> REVERSED : undo() rejected
```

A transaction can be undone only once; `REVERSED` is the final state.

## 4. Undo rules

1. Only a transaction with status `COMPLETED` can be undone.
2. Undo runs the opposite action of the same command, for the same amount and the same wallets.
3. Undo must respect all balance rules: no wallet's balance may become negative.
4. Undo either completes fully or has no effect at all (atomic).
5. The result of an undo, successful or rejected, is recorded in the audit history.

## 5. Failure scenarios

| Situation | Outcome | Error code / HTTP | Effect on data | Audit |
|---|---|---|---|---|
| Undo the same transaction again | Rejected | `transaction_already_reversed` / 409 | No change | `REVERSAL_REJECTED` |
| Undo a charge whose credit has been spent (for example, charge 100, then transfer 80) | Rejected | `insufficient_funds` / 409 | No change; the transaction stays `COMPLETED` | `REVERSAL_REJECTED` |
| Undo a transfer whose recipient has spent the money | Rejected | `insufficient_funds` / 409 | No change in either wallet | `REVERSAL_REJECTED` |
| Unknown transaction id | Rejected | `transaction_not_found` / 404 | No change | `REVERSAL_REJECTED` (without a transaction id) |
| Invalid id | Rejected | `invalid_payload` / 400 | No change | `REVERSAL_REJECTED` |

### Example failure output

Alice charged 100 and gave 80 to Bob; undoing the charge is now impossible because Alice has only 20:

```
7. undo of the charge rejected: insufficient_funds (credit already spent)
   balances unchanged    alice=20.00  bob=80.00
```

To resolve this, first undo the transfer (if Bob still has the money), and then the charge.
