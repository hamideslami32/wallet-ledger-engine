from django.urls import path

from . import views

urlpatterns = [
    path("wallets/", views.create_wallet),
    path("wallets/<uuid:wallet_id>/", views.get_wallet),
    path("wallets/<uuid:wallet_id>/charge/", views.charge),
    path("wallets/<uuid:wallet_id>/statement/", views.statement),
    path("transfers/", views.transfer),
    path("transactions/<uuid:transaction_id>/", views.get_transaction),
    path("transactions/<uuid:transaction_id>/undo/", views.undo),
    path("audit/", views.audit_trail),
]
