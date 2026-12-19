# Digital Wallet Ledger Engine

Software Design Principles course project (item 17), implemented in **Python / Django**.

This is the core of a credit wallet with three operations: **charge credit**, **internal transfer between users**, and **transaction reports**.
Transactions are modelled with the **Command** pattern, and every transaction can be **undone**.
Every operation is recorded in the **ledger** and the **audit log**.

To start: the short project report is `docs/report.pdf` (Persian) and the short run guide is `docs/run-guide.pdf`. Fuller documentation is in `docs/Wallet-Ledger-Engine-Documentation.pdf`.

Live web UI: **https://software.hamid-eslami.ir** (no login; the same code as this repository). The pages are in Persian.

## Project layout

```
wallet_ledger_engine/
├── manage.py
├── config/                       Django settings
├── wallet/
│   ├── domain/                   Domain layer (pure Python, no Django)
│   │   ├── entities.py           Wallet, TransactionRecord
│   │   ├── commands.py           Command, ChargeCommand, TransferCommand
│   │   ├── value_objects.py      to_amount, LedgerEntry
│   │   └── exceptions.py
│   ├── application/              Application layer
│   │   ├── invoker.py            CommandInvoker (execute, undo, history, audit)
│   │   ├── command_factory.py    CommandFactory
│   │   ├── services.py           WalletService (simple facade for the interface layer)
│   │   ├── ports.py              Repository and UnitOfWork interfaces
│   │   ├── audit.py              Audit event types (AuditAction)
│   │   └── dto.py
│   ├── infrastructure/           Django ORM implementations
│   │   ├── orm_models.py         Database models (ledger and audit are append-only)
│   │   └── repositories.py
│   ├── composition.py            Wires the implementations (composition root)
│   ├── views.py / urls.py        Interface layer (JSON API)
│   ├── web_views.py              Interface layer (web pages, on the same WalletService)
│   ├── web_present.py            Persian labels and messages for the web pages
│   ├── templates/ , static/      HTML templates, CSS and fonts
│   ├── management/commands/demo_scenario.py
│   └── tests/                    37 tests
├── deploy/                       nginx and systemd files for the live site
├── scripts/
│   ├── api_demo.py               Automatic API check against a running server
│   └── build_pdf/                Rebuild the documentation PDFs from the Markdown files
└── docs/
    ├── report.pdf                Short project report
    ├── run-guide.pdf             Short run guide
    ├── design.md                 Architecture, class diagram, Command pattern
    ├── undo-scenario.md          Transaction undo scenario
    ├── test-scenarios.md         Test scenarios
    └── Wallet-Ledger-Engine-Documentation.pdf   All documentation in one PDF
```

## How to run

### Requirements

- **Python 3.10 or later** (tested on 3.12 and 3.13). Check the version with `python --version` (`py --version` on Windows).
- **pip** (installed with Python).
- No database install is needed; SQLite is created automatically in `db.sqlite3`.
- Dependencies are listed in `requirements.txt`: **Django**, **whitenoise** (CSS and font files) and **gunicorn** (production server only).

### Step 1 — Create a virtual environment and install dependencies

From the `wallet_ledger_engine` folder, run these commands.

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

If PowerShell blocks the script, run this once and activate again:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.
In **CMD**, activate with `.venv\Scripts\activate.bat` instead.

After activation, the prompt starts with `(.venv)`.

### Step 2 — Create the database

```bash
python manage.py migrate
```

### Step 3 — Run the tests

```bash
python manage.py test
```

Expected output:

```
Found 37 test(s).
Creating test database for alias 'default'...
System check identified no issues (0 silenced).
.....................................
----------------------------------------------------------------------
Ran 37 tests in 0.2s

OK
```

### Step 4 — Run the demo scenario

```bash
python manage.py demo_scenario
```

This command charges, transfers, undoes, shows a rejected undo, then prints the statement and audit history. The output looks like this:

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

(The rest of the output also prints Alice's statement and the audit history of the undone transaction.)

### Step 5 — Run the server (web UI and API)

```bash
python manage.py runserver
```

The server is ready when you see:

```
Starting development server at http://127.0.0.1:8000/
Quit the server with CONTROL-C.
```

- Open `http://127.0.0.1:8000/` for the web UI: Register, User panel (charge, transfer, statement) and Manage (all transactions, undo, audit). Amounts in the web UI are shown in Rial with thousands separators. API routes are in the next section.
- To change the port: `python manage.py runserver 8080`.
- To check the API automatically on any system, run `python scripts/api_demo.py` in a second terminal (it creates wallets, tries charge, transfer and undo, and prints the reports).
- To stop the server: `Ctrl + C`.
- To start from scratch: stop the server, delete `db.sqlite3`, and run `migrate` again.

### Troubleshooting

| Message or problem | Cause and fix |
|---|---|
| `python: command not found` | Use `python3` (Linux and macOS) or `py` (Windows) instead of `python` |
| `No module named 'django'` | The virtual environment is not active, or `pip install -r requirements.txt` was not run |
| `no such table: wallet_wallet` | `python manage.py migrate` was not run |
| `Error: That port is already in use` | Use another port: `python manage.py runserver 8080` |
| `You have 1 unapplied migration(s)` | Run `python manage.py migrate` |
| The demo page does not open | Start the server with `python manage.py runserver` and open `http://127.0.0.1:8000/` |

## Rebuilding the documentation PDFs

The main PDF is built from `docs/design.md`, `docs/undo-scenario.md`, `docs/test-scenarios.md` and the "How to run" section of this file. The short report and run guide are built from `scripts/build_pdf/short/`. After changing those files, rebuild all three PDFs with one command. This needs Node.js and Google Chrome:

```bash
cd scripts/build_pdf
npm install
node build.mjs
```

## API

The optional `X-Actor` header sets the actor name recorded in the audit log.

| Method | Path | Body | Description |
|---|---|---|---|
| POST | `/wallets/` | `{"owner": "alice"}` | Create a wallet |
| GET | `/wallets/<id>/` | | Balance |
| POST | `/wallets/<id>/charge/` | `{"amount": "100.00"}` | Charge credit |
| POST | `/transfers/` | `{"source": "<id>", "target": "<id>", "amount": "40.00"}` | Internal transfer |
| POST | `/transactions/<id>/undo/` | | Undo a transaction |
| GET | `/transactions/<id>/` | | Transaction details and ledger entries |
| GET | `/wallets/<id>/statement/` | | Transaction report with the balance after each row |
| GET | `/audit/?transaction=<id>` | | Audit history (optional filter) |

```bash
curl -X POST localhost:8000/wallets/ -d '{"owner":"alice"}' -H 'Content-Type: application/json'
curl -X POST localhost:8000/wallets/<ALICE_ID>/charge/ -d '{"amount":"100.00"}' -H 'Content-Type: application/json' -H 'X-Actor: alice'
curl -X POST localhost:8000/transactions/<TX_ID>/undo/ -H 'X-Actor: admin'
```

Error codes: `400` invalid input, `404` wallet or transaction not found, `409` insufficient funds or a repeated undo.

## Mapping to the requested deliverables

| Deliverable | Location |
|---|---|
| Class diagram | `docs/design.md` section 3 |
| Command pattern document | `docs/design.md` section 4 |
| Transaction undo scenario | `docs/undo-scenario.md` |
| Command modelling with undo | `wallet/domain/commands.py`, `wallet/application/invoker.py` |
| Domain layer split | Section 2 of `docs/design.md` |
| Audit history | `AuditLogModel` and `CommandInvoker` |
| Test scenarios | `docs/test-scenarios.md` and `wallet/tests/` |
