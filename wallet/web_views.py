from __future__ import annotations

from django.shortcuts import render
from django.views.decorators.http import require_http_methods, require_POST

from .composition import build_service
from .domain.exceptions import DomainError
from .web_present import (
    ACTION_LABELS,
    clean_amount,
    flash,
    format_details,
    go,
    kind_label,
    owners_map,
    payload_rows,
    short_id,
    statement_lines,
    transaction_row,
)

ACTOR = "web"


@require_http_methods(["GET", "HEAD"])
def home(request):
    return render(request, "wallet/home.html")


@require_http_methods(["GET", "HEAD"])
def register(request):
    return render(request, "wallet/register.html", flash(request))


@require_POST
def open_wallet(request):
    try:
        wallet = build_service().open_wallet(request.POST.get("owner"), ACTOR)
    except DomainError as exc:
        return go("ui-register", error=exc)
    return go("ui-panel", ok="wallet_opened", query=f"wallet={wallet.id}")


@require_http_methods(["GET", "HEAD"])
def panel(request):
    service = build_service()
    wallets = service.list_wallets()
    wallet_id = request.GET.get("wallet")
    current = None
    lines = []
    if wallet_id:
        try:
            current = service.get_wallet(wallet_id)
            lines = list(reversed(statement_lines(service.get_statement(wallet_id))))[:5]
        except DomainError as exc:
            return go("ui-panel", error=exc)
    return render(
        request,
        "wallet/panel.html",
        {"wallets": wallets, "current": current, "lines": lines, **flash(request)},
    )


@require_POST
def charge(request):
    wallet_id = request.POST.get("wallet")
    service = build_service()
    try:
        actor = service.get_wallet(wallet_id).owner
        service.charge(wallet_id, clean_amount(request.POST.get("amount")), actor)
    except DomainError as exc:
        return go("ui-panel", error=exc, query=f"wallet={wallet_id}")
    return go("ui-panel", ok="charged", query=f"wallet={wallet_id}")


@require_POST
def transfer(request):
    source = request.POST.get("source")
    service = build_service()
    try:
        actor = service.get_wallet(source).owner
        service.transfer(
            source, request.POST.get("target"), clean_amount(request.POST.get("amount")), actor
        )
    except DomainError as exc:
        return go("ui-panel", error=exc, query=f"wallet={source}")
    return go("ui-panel", ok="transferred", query=f"wallet={source}")


@require_http_methods(["GET", "HEAD"])
def manage(request):
    service = build_service()
    wallets = service.list_wallets()
    owners = owners_map(wallets)
    transactions = [transaction_row(record, owners) for record in service.list_transactions(limit=30)]
    return render(
        request,
        "wallet/manage.html",
        {"wallets": wallets, "transactions": transactions, **flash(request)},
    )


@require_http_methods(["GET", "HEAD"])
def transaction(request, transaction_id):
    service = build_service()
    try:
        detail = service.get_transaction(transaction_id)
        wallets = service.list_wallets()
    except DomainError as exc:
        return go("ui-manage", error=exc)
    owners = owners_map(wallets)
    record = detail.record
    entries = [
        {
            "owner": owners.get(str(entry.wallet_id), str(entry.wallet_id)),
            "kind": kind_label(entry.kind),
            "reversal": kind_label(entry.kind) == "جبرانی",
            "delta": entry.delta,
            "created_at": entry.created_at,
        }
        for entry in detail.entries
    ]
    return render(
        request,
        "wallet/transaction.html",
        {
            "tx": transaction_row(record, owners),
            "payload_rows": payload_rows(record, owners),
            "entries": entries,
            **flash(request),
        },
    )


@require_POST
def undo(request, transaction_id):
    back = request.POST.get("back")
    try:
        build_service().undo(transaction_id, "admin")
    except DomainError as exc:
        if back == "detail":
            return go("ui-transaction", error=exc, args=[transaction_id])
        return go("ui-manage", error=exc)
    if back == "detail":
        return go("ui-transaction", ok="undone", args=[transaction_id])
    return go("ui-manage", ok="undone")


@require_POST
def undo_by_id(request):
    transaction_id = (request.POST.get("txid") or "").strip()
    try:
        build_service().undo(transaction_id, "admin")
    except DomainError as exc:
        return go("ui-manage", error=exc)
    return go("ui-manage", ok="undone")


@require_http_methods(["GET", "HEAD"])
def statement(request, wallet_id):
    try:
        statement_data = build_service().get_statement(wallet_id)
    except DomainError as exc:
        return go("ui-panel", error=exc)
    return render(
        request,
        "wallet/statement.html",
        {"st": statement_data, "lines": statement_lines(statement_data)},
    )


@require_http_methods(["GET", "HEAD"])
def audit(request):
    service = build_service()
    try:
        events = service.get_audit_trail(request.GET.get("transaction"))
        owners = owners_map(service.list_wallets())
    except DomainError as exc:
        return go("ui-manage", error=exc)
    rows = [
        {
            "timestamp": event.timestamp,
            "action": ACTION_LABELS.get(event.action, event.action),
            "actor": event.actor,
            "transaction_id": event.transaction_id,
            "short_id": short_id(event.transaction_id) if event.transaction_id else "",
            "details": format_details(event.details, owners),
        }
        for event in reversed(events)
    ][:100]
    return render(
        request,
        "wallet/audit.html",
        {"events": rows, "transaction": request.GET.get("transaction"), **flash(request)},
    )
