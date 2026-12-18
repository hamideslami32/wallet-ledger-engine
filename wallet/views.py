"""Interface layer: thin JSON API over WalletService."""
from __future__ import annotations

import functools
import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .composition import build_service
from .domain.exceptions import (
    DomainError,
    InsufficientFunds,
    InvalidAmount,
    InvalidPayload,
    SameWalletTransfer,
    TransactionAlreadyReversed,
    TransactionNotFound,
    UnknownCommandType,
    WalletNotFound,
)

_HTTP_STATUS = {
    InvalidAmount: 400,
    InvalidPayload: 400,
    SameWalletTransfer: 400,
    UnknownCommandType: 400,
    WalletNotFound: 404,
    TransactionNotFound: 404,
    InsufficientFunds: 409,
    TransactionAlreadyReversed: 409,
}


def api(methods):
    def decorator(view):
        @csrf_exempt
        @require_http_methods(methods)
        @functools.wraps(view)
        def wrapper(request, *args, **kwargs):
            try:
                return view(request, *args, **kwargs)
            except DomainError as exc:
                status = _HTTP_STATUS.get(type(exc), 400)
                return JsonResponse({"error": exc.code, "message": str(exc)}, status=status)

        return wrapper

    return decorator


def _body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        raise InvalidPayload("request body must be valid JSON") from None
    if not isinstance(data, dict):
        raise InvalidPayload("JSON object expected")
    return data


def _actor(request) -> str:
    return request.headers.get("X-Actor", "anonymous")[:120]


def _iso(value):
    return value.isoformat() if value else None


def _wallet(w) -> dict:
    return {"id": str(w.id), "owner": w.owner, "balance": str(w.balance)}


def _tx(r) -> dict:
    return {
        "id": str(r.id),
        "type": r.type,
        "payload": r.payload,
        "actor": r.actor,
        "status": r.status.value,
        "created_at": _iso(r.created_at),
        "reversed_at": _iso(r.reversed_at),
    }


@api(["POST"])
def create_wallet(request):
    wallet = build_service().open_wallet(_body(request).get("owner"), _actor(request))
    return JsonResponse(_wallet(wallet), status=201)


@api(["GET"])
def get_wallet(request, wallet_id):
    return JsonResponse(_wallet(build_service().get_wallet(wallet_id)))


@api(["POST"])
def charge(request, wallet_id):
    record = build_service().charge(wallet_id, _body(request).get("amount"), _actor(request))
    return JsonResponse(_tx(record), status=201)


@api(["POST"])
def transfer(request):
    data = _body(request)
    record = build_service().transfer(
        data.get("source"), data.get("target"), data.get("amount"), _actor(request)
    )
    return JsonResponse(_tx(record), status=201)


@api(["POST"])
def undo(request, transaction_id):
    return JsonResponse(_tx(build_service().undo(transaction_id, _actor(request))))


@api(["GET"])
def get_transaction(request, transaction_id):
    detail = build_service().get_transaction(transaction_id)
    data = _tx(detail.record)
    data["entries"] = [
        {
            "wallet_id": str(e.wallet_id),
            "kind": e.kind.value,
            "delta": str(e.delta),
            "created_at": _iso(e.created_at),
        }
        for e in detail.entries
    ]
    return JsonResponse(data)


@api(["GET"])
def statement(request, wallet_id):
    st = build_service().get_statement(wallet_id)
    return JsonResponse(
        {
            "wallet_id": str(st.wallet_id),
            "owner": st.owner,
            "balance": str(st.balance),
            "lines": [
                {
                    "transaction_id": str(l.transaction_id),
                    "type": l.transaction_type,
                    "kind": l.kind.value,
                    "delta": str(l.delta),
                    "balance_after": str(l.balance_after),
                    "created_at": _iso(l.created_at),
                }
                for l in st.lines
            ],
        }
    )


@api(["GET"])
def audit_trail(request):
    events = build_service().get_audit_trail(request.GET.get("transaction"))
    return JsonResponse(
        {
            "events": [
                {
                    "id": e.id,
                    "timestamp": _iso(e.timestamp),
                    "action": e.action,
                    "actor": e.actor,
                    "transaction_id": str(e.transaction_id) if e.transaction_id else None,
                    "details": e.details,
                }
                for e in events
            ]
        }
    )
