from django.urls import path

from . import views, web_views

urlpatterns = [
    path("", web_views.home, name="ui-home"),
    path("app/register/", web_views.register, name="ui-register"),
    path("app/panel/", web_views.panel, name="ui-panel"),
    path("app/manage/", web_views.manage, name="ui-manage"),
    path("app/wallets/", web_views.open_wallet, name="ui-open-wallet"),
    path("app/charge/", web_views.charge, name="ui-charge"),
    path("app/transfer/", web_views.transfer, name="ui-transfer"),
    path("app/transactions/<uuid:transaction_id>/", web_views.transaction, name="ui-transaction"),
    path("app/transactions/<uuid:transaction_id>/undo/", web_views.undo, name="ui-undo"),
    path("app/undo/", web_views.undo_by_id, name="ui-undo-id"),
    path("app/wallets/<uuid:wallet_id>/statement/", web_views.statement, name="ui-statement"),
    path("app/audit/", web_views.audit, name="ui-audit"),
    path("wallets/", views.create_wallet),
    path("wallets/<uuid:wallet_id>/", views.get_wallet),
    path("wallets/<uuid:wallet_id>/charge/", views.charge),
    path("wallets/<uuid:wallet_id>/statement/", views.statement),
    path("transfers/", views.transfer),
    path("transactions/<uuid:transaction_id>/", views.get_transaction),
    path("transactions/<uuid:transaction_id>/undo/", views.undo),
    path("audit/", views.audit_trail),
]
