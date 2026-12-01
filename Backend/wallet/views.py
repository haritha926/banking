from django.db.models import Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Merchant
from accounts.permissions import IsCustomer
from payments.models import Payment

from .models import Wallet
from .serializers import WalletSerializer


class CustomerWalletView(APIView):
    """Returns the authenticated customer's wallet balance, payment summary, and registered merchants."""

    permission_classes = [IsCustomer]

    def get(self, request):
        wallet = Wallet.objects.select_related('user__profile').filter(user=request.user).first()
        if wallet is None:
            return Response(
                {'detail': 'Wallet not found for this customer.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        customer_payments = Payment.objects.filter(customer=request.user)
        pending_total = customer_payments.filter(status=Payment.STATUS_PROVIDER_PENDING).aggregate(
            total=Sum('amount')
        )['total'] or 0
        posted_total = customer_payments.filter(status=Payment.STATUS_LEDGER_POSTED).aggregate(
            total=Sum('amount')
        )['total'] or 0

        merchants = list(
            Merchant.objects.order_by('id').values('merchant_id', 'business_name')
        )

        data = WalletSerializer(wallet).data
        data['full_name'] = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
        data['merchants'] = merchants
        data['summary'] = {
            'total_count': customer_payments.count(),
            'pending_count': customer_payments.filter(status=Payment.STATUS_PROVIDER_PENDING).count(),
            'posted_count': customer_payments.filter(status=Payment.STATUS_LEDGER_POSTED).count(),
            'failed_count': customer_payments.filter(status=Payment.STATUS_FAILED).count(),
            'pending_amount': f"{pending_total:.2f}",
            'posted_amount': f"{posted_total:.2f}",
        }
        return Response(data, status=status.HTTP_200_OK)
