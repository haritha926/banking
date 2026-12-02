from decimal import Decimal

from django.db.models import Count, Q, Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Merchant
from accounts.permissions import IsMerchant
from payments.models import Payment
from payments.serializers import PaymentSerializer
from settlements.models import SettlementBatch, SettlementTransaction
from settlements.serializers import SettlementBatchSerializer


def _get_merchant_for_request(user):
    """Returns the Merchant linked to the authenticated user, or None."""
    return Merchant.objects.select_related('user__profile').filter(user=user).first()


def _build_merchant_metrics(merchant):
    """Builds DB-aggregated metrics and profile info strictly for the given merchant."""
    agg = Payment.objects.filter(merchant=merchant).aggregate(
        total_count=Count('id', distinct=True),
        pending_count=Count('id', filter=Q(status=Payment.STATUS_PROVIDER_PENDING), distinct=True),
        posted_count=Count('id', filter=Q(status=Payment.STATUS_LEDGER_POSTED), distinct=True),
        failed_count=Count('id', filter=Q(status=Payment.STATUS_FAILED), distinct=True),
        pending_amount=Sum('amount', filter=Q(status=Payment.STATUS_PROVIDER_PENDING)),
        posted_amount=Sum('amount', filter=Q(status=Payment.STATUS_LEDGER_POSTED)),
        failed_amount=Sum('amount', filter=Q(status=Payment.STATUS_FAILED)),
    )

    settled_total = (
        SettlementTransaction.objects.filter(batch__merchant=merchant).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    settlement_batch_count = SettlementBatch.objects.filter(merchant=merchant).count()

    pending_total = agg['pending_amount'] or Decimal('0.00')
    received_total = agg['posted_amount'] or Decimal('0.00')
    failed_total = agg['failed_amount'] or Decimal('0.00')
    successful_count = agg['posted_count'] or 0
    pos_status = 'ACTIVE' if merchant.user.is_active else 'INACTIVE'
    owner_name = f'{merchant.user.first_name} {merchant.user.last_name}'.strip() or merchant.user.username

    return {
        'id': merchant.id,
        'merchant_id': merchant.merchant_id,
        'business_name': merchant.business_name,
        'username': merchant.user.username,
        'email': merchant.user.email or '',
        'owner_name': owner_name,
        'pos_status': pos_status,
        'account_status': pos_status,
        'currency': 'LRD',
        'created_at': merchant.created_at,
        'updated_at': merchant.updated_at,
        'total_incoming_count': agg['total_count'] or 0,
        'payable_balance': f'{merchant.payable_balance:.2f}',
        'total_received_amount': f'{received_total:.2f}',
        'settled_simulated_total': f'{settled_total:.2f}',
        'unsettled_payable_balance': f'{(merchant.payable_balance - settled_total):.2f}',
        'pending_incoming_amount': f'{pending_total:.2f}',
        'failed_amount': f'{failed_total:.2f}',
        'pending_count': agg['pending_count'] or 0,
        'posted_count': successful_count,
        'successful_payment_count': successful_count,
        'failed_count': agg['failed_count'] or 0,
        'settlement_batch_count': settlement_batch_count,
    }


class MerchantOverviewView(APIView):
    """Returns merchant payable balance, incoming payments, payment history, and settlement history."""

    permission_classes = [IsMerchant]

    def get(self, request):
        merchant = _get_merchant_for_request(request.user)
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

        batches_qs = (
            SettlementBatch.objects.filter(merchant=merchant)
            .select_related('merchant', 'created_by')
            .prefetch_related('transactions__payment__customer__profile')
            .order_by('-created_at')
        )

        return Response(
            {
                'merchant': _build_merchant_metrics(merchant),
                'incoming_payments': PaymentSerializer(pending_payments, many=True).data,
                'payment_history': PaymentSerializer(payments_qs, many=True).data,
                'settlement_history': SettlementBatchSerializer(batches_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class MerchantProfileView(APIView):
    """Returns only the authenticated merchant's business profile and real-time DB metrics."""

    permission_classes = [IsMerchant]

    def get(self, request):
        merchant = _get_merchant_for_request(request.user)
        if merchant is None:
            return Response(
                {'detail': 'Merchant profile not found for this user.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response({'profile': _build_merchant_metrics(merchant)}, status=status.HTTP_200_OK)


class MerchantTransactionListView(APIView):
    """Lists incoming transactions scoped strictly to the authenticated merchant."""

    permission_classes = [IsMerchant]

    def get(self, request):
        merchant = _get_merchant_for_request(request.user)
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

        status_filter = (request.query_params.get('status') or '').strip().upper()
        if status_filter:
            payments_qs = payments_qs.filter(status=status_filter)

        category_filter = (request.query_params.get('category') or '').strip().upper()
        if category_filter:
            payments_qs = payments_qs.filter(category=category_filter)

        query = (request.query_params.get('q') or '').strip()
        if query:
            payments_qs = payments_qs.filter(
                Q(reference__icontains=query)
                | Q(customer__profile__phone__icontains=query)
                | Q(customer__first_name__icontains=query)
                | Q(customer__last_name__icontains=query)
                | Q(description__icontains=query)
            )

        return Response(
            {
                'merchant': _build_merchant_metrics(merchant),
                'transactions': PaymentSerializer(payments_qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )
