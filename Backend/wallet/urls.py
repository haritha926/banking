from django.urls import path

from .views import (
    CreateRechargeOrderView,
    CustomerRechargeListView,
    CustomerWalletView,
    RechargeWebhookView,
    SandboxGatewayCallbackView,
    VerifyRechargePaymentView,
)

urlpatterns = [
    path('', CustomerWalletView.as_view(), name='customer-wallet'),
    path('recharge/', CustomerRechargeListView.as_view(), name='wallet-recharge-list'),
    path('recharge/orders/', CreateRechargeOrderView.as_view(), name='wallet-recharge-create-order'),
    path('recharge/verify/', VerifyRechargePaymentView.as_view(), name='wallet-recharge-verify'),
    path('recharge/sandbox-callback/', SandboxGatewayCallbackView.as_view(), name='wallet-recharge-sandbox-callback'),
    path('recharge/webhook/', RechargeWebhookView.as_view(), name='wallet-recharge-webhook'),
]
