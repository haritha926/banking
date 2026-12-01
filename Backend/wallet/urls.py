from django.urls import path

from .views import CustomerWalletView

urlpatterns = [
    path('', CustomerWalletView.as_view(), name='customer-wallet'),
]
