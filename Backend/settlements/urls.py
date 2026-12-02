from django.urls import path

from ledger.views import AdminLedgerListView
from settlements.views import (
    AdminAccountsListView,
    AdminDashboardStatsView,
    AdminEligibleSettlementPaymentsView,
    AdminPaymentListView,
    AdminProcessPaymentView,
    AdminRechargeListView,
    AdminReconciliationView,
    AdminSettlementBatchListCreateView,
)

urlpatterns = [
    path('dashboard/', AdminDashboardStatsView.as_view(), name='admin-dashboard'),
    path('accounts/', AdminAccountsListView.as_view(), name='admin-accounts'),
    path('recharges/', AdminRechargeListView.as_view(), name='admin-recharges'),
    path('payments/', AdminPaymentListView.as_view(), name='admin-payments'),
    path('payments/<int:payment_id>/process/', AdminProcessPaymentView.as_view(), name='admin-process-payment'),
    path('ledger/', AdminLedgerListView.as_view(), name='admin-ledger'),
    path('settlements/eligible/', AdminEligibleSettlementPaymentsView.as_view(), name='admin-settlements-eligible'),
    path('settlements/', AdminSettlementBatchListCreateView.as_view(), name='admin-settlements'),
    path('reconciliation/', AdminReconciliationView.as_view(), name='admin-reconciliation'),
]
