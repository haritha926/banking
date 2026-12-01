from decimal import Decimal

from django.db.models import Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Merchant
from accounts.permissions import IsMerchant
from payments.models import Payment
from payments.serializers import PaymentSerializer
from settlements.models import SettlementBatch, SettlementTransaction
from settlements.serializers import SettlementBatchSerializer


class MerchantOverviewView(APIView):
    """Returns merchant payable balance, incoming payments, payment history, and settlement history."""

    permission_classes = [IsMerchant]

    def get(self, request):
        merchant = Merchant.objects.filter(user=request.user).first()
        if merchant is None:
            return Response(
                {'detail': 'Merchant profile not found for this user.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        payments_qs = (
            Payment.objects.filter(merchant=merchant)
            .select_related('customer__profile', 'merchant', 'processed_by', 'settlement_transaction__batch')
            .order_by('-created_at')
        )
        pending_payments = payments_qs.filter(status=Payment.STATUS_PROVIDER_PENDING)
        posted_payments = payments_qs.filter(status=Payment.STATUS_LEDGER_POSTED)
        failed_payments = payments_qs.filter(status=Payment.STATUS_FAILED)

        batches_qs = (
            SettlementBatch.objects.filter(merchant=merchant)
            .select_related('merchant', 'created_by')
            .prefetch_related('transactions__payment__customer__profile')
            .order_by('-created_at')
        )

        settled_total = (
            SettlementTransaction.objects.filter(batch__merchant=merchant).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        pending_total = pending_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        return Response(
            {
                'merchant': {
                    'merchant_id': merchant.merchant_id,
                    'business_name': merchant.business_name,
                    'pos_status': 'ACTIVE',
                    'total_incoming_count': payments_qs.count(),
                    'payable_balance': f'{merchant.payable_balance:.2f}',
                    'settled_simulated_total': f'{settled_total:.2f}',
                    'unsettled_payable_balance': f'{(merchant.payable_balance - settled_total):.2f}',
                    'pending_incoming_amount': f'{pending_total:.2f}',
                    'pending_count': pending_payments.count(),
                    'posted_count': posted_payments.count(),
                    'failed_count': failed_payments.count(),
                    'settlement_batch_count': batches_qs.count(),
                },
                'incoming_payments': PaymentSerializer(pending_payments, many=True).data,
                'payment_history': PaymentSerializer(payments_qs, many=True).data,
                'settlement_history': SettlementBatchSerializer(batches_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )
