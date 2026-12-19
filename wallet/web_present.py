from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.shortcuts import redirect
from django.urls import reverse

TYPE_LABELS = {"CHARGE": "شارژ", "TRANSFER": "انتقال"}
KIND_LABELS = {"POSTING": "اصلی", "REVERSAL": "جبرانی"}
STATUS_LABELS = {"COMPLETED": "انجام‌شده", "REVERSED": "لغوشده"}
ACTION_LABELS = {
    "WALLET_OPENED": "ساخت حساب",
    "COMMAND_EXECUTED": "اجرای تراکنش",
    "COMMAND_REJECTED": "رد درخواست",
    "TRANSACTION_REVERSED": "لغو تراکنش",
    "REVERSAL_REJECTED": "رد لغو",
}
MESSAGES = {
    "wallet_opened": "حساب ساخته شد.",
    "charged": "شارژ انجام شد.",
    "transferred": "انتقال انجام شد.",
    "undone": "تراکنش لغو شد.",
}
ERRORS = {
    "invalid_amount": "مبلغ نامعتبر است. مبلغ را به ریال و به‌صورت عدد مثبت وارد کنید.",
    "invalid_payload": "اطلاعات فرم کامل یا درست نیست.",
    "insufficient_funds": "موجودی کافی نیست.",
    "same_wallet_transfer": "مبدأ و مقصد یکی هستند.",
    "wallet_not_found": "حساب پیدا نشد.",
    "transaction_not_found": "تراکنش پیدا نشد.",
    "transaction_already_reversed": "این تراکنش قبلاً لغو شده است.",
}
DETAIL_KEYS = {
    "type": "نوع فرمان",
    "amount": "مبلغ",
    "wallet_id": "حساب",
    "source_id": "مبدأ",
    "target_id": "مقصد",
    "owner": "نام",
    "error": "دلیل رد",
    "message": "پیام",
    "requested_transaction_id": "تراکنش درخواستی",
}


def flash(request):
    return {
        "ok": MESSAGES.get(request.GET.get("ok", "")),
        # Only known codes are shown, so a link cannot put arbitrary text on the page.
        "error": ERRORS.get(code, "درخواست انجام نشد.") if (code := request.GET.get("error")) else None,
    }


def go(name, ok=None, error=None, query="", args=None):
    url = reverse(name, args=args or [])
    parts = []
    if query:
        parts.append(query)
    if ok:
        parts.append(f"ok={ok}")
    elif error:
        parts.append(f"error={error.code}")
    if parts:
        url += "?" + "&".join(parts)
    return redirect(url)


CURRENCY = "ریال"
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def clean_amount(raw):
    """Form input to a plain number string: Persian digits and separators are allowed."""
    if raw is None:
        return None
    return str(raw).translate(_DIGITS).replace(",", "").replace("٬", "").replace("،", "").strip()


def rial(value, signed=False):
    """1250000 -> '1,250,000 ریال'; decimals are shown only when present."""
    if value is None or value == "":
        return "—"
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return str(value)
    text = f"{abs(amount):,.0f}" if amount == amount.to_integral_value() else f"{abs(amount):,.2f}"
    sign = "-" if amount < 0 else ("+" if signed and amount > 0 else "")
    return f"{sign}{text} {CURRENCY}"


def owners_map(wallets):
    return {str(w.id): w.owner for w in wallets}


def short_id(value):
    return str(value)[:8]


def describe(record, owners):
    payload = record.payload
    if record.type == "CHARGE":
        return owners.get(payload.get("wallet_id"), "؟")
    if record.type == "TRANSFER":
        source = owners.get(payload.get("source_id"), "؟")
        target = owners.get(payload.get("target_id"), "؟")
        return f"{source} به {target}"
    return ""


def kind_label(kind):
    value = kind.value if hasattr(kind, "value") else kind
    return KIND_LABELS.get(value, value)


def type_label(tx_type):
    return TYPE_LABELS.get(tx_type, tx_type)


def status_label(status):
    value = status.value if hasattr(status, "value") else status
    return STATUS_LABELS.get(value, value)


def _owner_or_id(value, owners):
    return owners.get(str(value), str(value))


def format_details(details, owners):
    if not details:
        return "—"
    parts = []
    tx_type = details.get("type")
    if tx_type:
        parts.append(f"{DETAIL_KEYS['type']}: {type_label(tx_type)}")
    payload = details.get("payload") if isinstance(details.get("payload"), dict) else {}
    for key in ("wallet_id", "source_id", "target_id", "amount"):
        if key in payload:
            raw = payload[key]
            shown = _owner_or_id(raw, owners) if key != "amount" else rial(raw)
            parts.append(f"{DETAIL_KEYS[key]}: {shown}")
    for key in ("owner", "wallet_id", "error", "message", "requested_transaction_id"):
        if key in details and key not in payload:
            raw = details[key]
            shown = _owner_or_id(raw, owners) if key == "wallet_id" else raw
            parts.append(f"{DETAIL_KEYS[key]}: {shown}")
    return " · ".join(parts) if parts else "—"


def statement_lines(statement, owners=None):
    rows = []
    for line in statement.lines:
        rows.append(
            {
                "transaction_id": line.transaction_id,
                "short_id": short_id(line.transaction_id),
                "type": type_label(line.transaction_type),
                "kind": kind_label(line.kind),
                "reversal": kind_label(line.kind) == "جبرانی",
                "delta": line.delta,
                "balance_after": line.balance_after,
                "created_at": line.created_at,
            }
        )
    return rows


def transaction_row(record, owners):
    reversed_tx = record.status.value == "REVERSED"
    return {
        "id": record.id,
        "short_id": short_id(record.id),
        "type": type_label(record.type),
        "who": describe(record, owners),
        "amount": record.payload.get("amount"),
        "actor": record.actor,
        "status": status_label(record.status),
        "reversed": reversed_tx,
        "created_at": record.created_at,
        "reversed_at": record.reversed_at,
    }


def payload_rows(record, owners):
    payload = record.payload
    rows = []
    if record.type == "CHARGE":
        rows.append(("حساب", owners.get(payload.get("wallet_id"), payload.get("wallet_id"))))
        rows.append(("مبلغ", rial(payload.get("amount"))))
    elif record.type == "TRANSFER":
        rows.append(("مبدأ", owners.get(payload.get("source_id"), payload.get("source_id"))))
        rows.append(("مقصد", owners.get(payload.get("target_id"), payload.get("target_id"))))
        rows.append(("مبلغ", rial(payload.get("amount"))))
    return rows
