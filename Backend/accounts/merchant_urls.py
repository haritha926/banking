from django.urls import path

from accounts.merchant_views import MerchantOverviewView

urlpatterns = [
    path('overview/', MerchantOverviewView.as_view(), name='merchant-overview'),
]
