# System Design

## 1. Project scope

The system does three things:

1. **Charge credit**: add credit to a wallet.
2. **Internal transfer**: move credit from one user's wallet to another's.
3. **Transaction report**: a statement for each wallet with the balance after every row.

In addition, every transaction can be **undone**, and every important event is recorded in the **audit history**.

## 2. Layered architecture

| Layer | Path | Responsibility | Depends on |
|---|---|---|---|
| Domain | `wallet/domain/` | Business rules: `Wallet`, commands, amount validation, exceptions | Nothing (pure Python) |
| Application | `wallet/application/` | `CommandInvoker`, `CommandFactory`, `WalletService`, Repository and UnitOfWork interfaces | Domain only |
| Infrastructure | `wallet/infrastructure/` | ORM models, Repository and UnitOfWork implementations | Domain, Application, Django |
| Interface | `wallet/views.py`, `wallet/web_views.py`, `wallet/urls.py` | JSON API and web pages; both call only `WalletService` and turn domain exceptions into HTTP codes or page messages | Application, Django |
| Composition root | `wallet/composition.py` | The only place where the real implementations are chosen | All layers |

**Dependency rule:** dependencies point inward only (towards the domain). The `domain` and `application` folders contain no `import django`,
so the business rules can be tested without a database or a web server (`wallet/tests/test_domain.py`).
The application layer knows only the interfaces (`ports.py`); the infrastructure layer provides their implementations (Dependency Inversion Principle).

## 3. Class diagram

For readability the class diagram is split into three parts. Each part covers one topic, and together they cover all the classes and relationships in the system. `CommandInvoker` and `CommandFactory` link the parts, which is why they appear in more than one diagram.

### 3.1 The Command pattern

The pattern roles at a glance: `CommandFactory` creates the command, `CommandInvoker` executes or undoes it, `ChargeCommand` and `TransferCommand` are the concrete commands, and `Wallet` is the receiver that does the real work.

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

### 3.2 Application layer

`WalletService` is a simple facade for the interface layer and hands the work to `CommandInvoker`. The invoker records every execution in a `TransactionRecord`.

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

### 3.3 Ports and infrastructure implementations

The `<<interface>>` types are defined in the application layer and implemented by Django (Dependency Inversion Principle).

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

> To export any diagram as an image (PNG/PDF), paste its code into [mermaid.live](https://mermaid.live).

## 4. The Command pattern

### 4.1 Roles

| Pattern role | Class in the project | Description |
|---|---|---|
| Command | `Command` (`domain/commands.py`) | Abstract interface with `execute()` and `undo()` |
| ConcreteCommand | `ChargeCommand`, `TransferCommand` | Each knows how to execute and how to compensate |
| Receiver | `Wallet` | Does the real work (`deposit` and `withdraw`) |
| Invoker | `CommandInvoker` (`application/invoker.py`) | Runs the command and records history and audit |
| Client | `CommandFactory` | Builds the command and connects the receivers to it |
| History | `TransactionRecord` with its ledger entries | The serialized, executed command; the basis for Undo |

### 4.2 Execute and undo flow

- **Execute:** `WalletService.charge/transfer` → `CommandInvoker.execute(type, payload, actor)` → `CommandFactory.create` (loads and locks the wallets) → `command.execute()` → save the balances, the `TransactionRecord`, the ledger entries (kind `POSTING`) and the `COMMAND_EXECUTED` audit event, all in one database transaction.
- **Undo:** `CommandInvoker.undo(transaction_id, actor)` → read the `TransactionRecord` → rebuild the command from `type` and `payload` → `command.undo()` → record the compensating entries (kind `REVERSAL`), change the status to `REVERSED` and record `TRANSACTION_REVERSED`.

### 4.3 Why commands are serializable

In a web application an undo request usually arrives in a different request, or even a different process, so an in-memory Undo stack is not enough.
Each command is turned into a small JSON object by `to_payload()`, stored together with its `type` in the transactions table, and rebuilt by `CommandFactory`.
In this project the "command history" is the transactions table itself, and unlike an in-memory stack it survives a restart.

### 4.4 Atomic execute and undo

In both `execute` and `undo`, the first operation that can fail (`withdraw`) runs before any change is made.
So if a command fails, no balance has changed. On top of that, `CommandInvoker` runs all database changes inside one `UnitOfWork`
and rolls everything back on error.

## 5. Design decisions

1. **Undo means a compensating transaction, not deletion.** No row is deleted or edited. Undo adds `REVERSAL` entries to the ledger, so the report and the audit stay complete and reviewable.
2. **Ledger invariant.** For every wallet, the sum of the `delta` of its ledger entries equals its balance, and the balance never goes negative (checked in the domain and also guaranteed in the database by a `CheckConstraint`). The test `test_ledger_sum_equals_balance_after_mixed_operations` checks this invariant.
3. **Rejected requests are audited.** When a command is rejected (for example, insufficient funds), the money changes are rolled back, but a `COMMAND_REJECTED` or `REVERSAL_REJECTED` event is written and committed in a separate `UnitOfWork`.
4. **Append-only ledger and audit log.** At the ORM level `AppendOnlyModel` rejects `save` on an existing row, `delete`, and `QuerySet.update/delete`. (A real system should also enforce this with database permissions or a trigger.)
5. **Fixed lock order.** `CommandFactory` always locks wallets in id order (`select_for_update`), so two opposite concurrent transfers (A→B and B→A) cannot deadlock.
6. **Amounts use `Decimal`.** `float` is never used for money; an amount must be positive, have at most two decimal places and stay below the defined limit.
7. **Domain errors.** Every business-rule violation is a subclass of `DomainError` with a stable `code`. Converting them to HTTP codes happens only in the interface layer.

## 6. Design principles applied

| Principle | Example in the project |
|---|---|
| SRP | `Wallet` holds only the balance rules; `CommandInvoker` only runs and records; `WalletService` only coordinates; repositories only store |
| OCP | A new command = one new class + one line in `CommandFactory.REGISTRY`, with no change to `CommandInvoker` |
| LSP | `ChargeCommand` and `TransferCommand` can replace `Command` anywhere it is expected |
| ISP | Small, separate interfaces: `WalletRepository`, `TransactionRepository`, `AuditRepository`, `UnitOfWork` |
| DIP | `application` depends on `ports.py`, not on Django; the implementations are injected in `composition.py` |

### Design patterns applied

| Pattern | Class or file | Use in the project |
|---|---|---|
| Command | `Command`, `ChargeCommand`, `TransferCommand`, `CommandInvoker` | Every transaction is an object with `execute()` and `undo()` (section 4) |
| Factory (with a registry) | `CommandFactory.REGISTRY` | Builds a command from `type` and `payload`, both for a fresh execution and for rebuilding it on undo |
| Facade | `WalletService` | A simple front for the interface layer; the views know nothing about the invoker or the repositories |
| Repository | `WalletRepository`, `TransactionRepository`, `AuditRepository` | Separates the application logic from how data is stored |
| Unit of Work | `UnitOfWork`, `DjangoUnitOfWork` | All changes of one execute or undo are committed together or not at all |
| Ports and Adapters | `ports.py` (ports), `infrastructure/repositories.py` (adapters) | The application layer knows only the interfaces and Django stays at the edge of the system |
| Composition Root / dependency injection | `composition.py` | The only place where the real implementations are built and wired together |
| Value Object | `LedgerEntry` and the validated `Decimal` amount (`to_amount`) | Immutable values without identity |

## 7. Adding a new command (for example, withdraw)

1. In `domain/commands.py` write the class `WithdrawCommand(Command)` with `TYPE = "WITHDRAW"` (`execute`, `undo`, `to_payload`, `wallet_ids_from_payload`, `from_payload`).
2. Register it in `CommandFactory.REGISTRY`.
3. Add a method to `WalletService` and a route in `views.py` (and, if needed, a form in `web_views.py`).

No change is needed in `CommandInvoker`, the ledger, the audit or the undo logic.

## 8. Limitations and possible extensions

- Authentication and authorization are not implemented; the actor name is read from the `X-Actor` header. In a real system it should come from the authenticated user, and only permitted roles should be able to undo.
- The default database is SQLite, which does not support `select_for_update` (the locks have no effect). Use PostgreSQL for real concurrency.
- There is only one currency, and there is no idempotency key to prevent a repeated request from being recorded twice.
- Undoing a transaction whose money has been spent is rejected (`insufficient_funds`); chained undo of dependent transactions is not supported.
