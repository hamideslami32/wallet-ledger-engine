"""Domain exceptions.

Every business-rule violation is a ``DomainError``. The ``code`` attribute is a
stable machine-readable identifier that is stored in the audit log and returned
by the API; the HTTP status mapping lives in the interface layer, not here.
"""


class DomainError(Exception):
    code = "domain_error"


class InvalidAmount(DomainError):
    code = "invalid_amount"


class InvalidPayload(DomainError):
    code = "invalid_payload"


class InsufficientFunds(DomainError):
    code = "insufficient_funds"


class SameWalletTransfer(DomainError):
    code = "same_wallet_transfer"


class WalletNotFound(DomainError):
    code = "wallet_not_found"


class TransactionNotFound(DomainError):
    code = "transaction_not_found"


class TransactionAlreadyReversed(DomainError):
    code = "transaction_already_reversed"


class UnknownCommandType(DomainError):
    code = "unknown_command_type"


class ImmutableRecordError(Exception):
    """Raised when code tries to modify or delete an append-only record.

    This is a programming error (not a business error), so it is deliberately
    *not* a DomainError.
    """
