"""Audit trail vocabulary.

Auditing is an application concern (who asked for what, and what happened), not
a business rule, so these constants live in the application layer.
"""


class AuditAction:
    WALLET_OPENED = "WALLET_OPENED"
    COMMAND_EXECUTED = "COMMAND_EXECUTED"
    COMMAND_REJECTED = "COMMAND_REJECTED"
    TRANSACTION_REVERSED = "TRANSACTION_REVERSED"
    REVERSAL_REJECTED = "REVERSAL_REJECTED"
