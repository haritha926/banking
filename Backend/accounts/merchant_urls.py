from django.urls import path

from accounts.merchant_views import (
    MerchantOverviewView,
    MerchantProfileView,
    MerchantTransactionListView,
)

urlpatterns = [
    path('overview/', MerchantOverviewView.as_view(), name='merchant-overview'),
    path('profile/', MerchantProfileView.as_view(), name='merchant-profile'),
    path('transactions/', MerchantTransactionListView.as_view(), name='merchant-transactions'),
]
