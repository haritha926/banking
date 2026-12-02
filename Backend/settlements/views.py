from decimal import Decimal

from django.db.models import Count, Q, Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Merchant, UserProfile
from accounts.permissions import IsAdminRole
from ledger.models import LedgerEntry
from payments.models import Payment
from payments.serializers import PaymentSerializer
from payments.services import (
    InsufficientWalletBalanceError,
    PaymentProcessingError,
    process_payment,
)
from settlements.models import ReconciliationRecord, SettlementBatch, SettlementTransaction
from settlements.serializers import SettlementBatchSerializer
from settlements.services import SettlementError, create_settlement_batch
from wallet.models import Wallet, WalletRecharge
from wallet.serializers import WalletRechargeSerializer


def build_reconciliation_payload():
    """Computes live financial reconciliation checks and statuses."""
    total_wallet_balance = Wallet.objects.aggregate(total=Sum('balance'))['total'] or Decimal('0.00')
    total_merchant_payable = Merchant.objects.aggregate(total=Sum('payable_balance'))['total'] or Decimal('0.00')

    posted_payments = Payment.objects.filter(status=Payment.STATUS_LEDGER_POSTED)
    pending_payments = Payment.objects.filter(status=Payment.STATUS_PROVIDER_PENDING)
    failed_payments = Payment.objects.filter(status=Payment.STATUS_FAILED)
    completed_recharges = WalletRecharge.objects.filter(status=WalletRecharge.STATUS_COMPLETED)

    total_posted = posted_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_pending = pending_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_failed = failed_payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_recharged = completed_recharges.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    total_debits = (
        LedgerEntry.objects.filter(entry_type=LedgerEntry.ENTRY_DEBIT).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    total_credits = (
        LedgerEntry.objects.filter(entry_type=LedgerEntry.ENTRY_CREDIT).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    payment_credits = (
        LedgerEntry.objects.filter(payment__isnull=False, entry_type=LedgerEntry.ENTRY_CREDIT).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    recharge_credits = (
        LedgerEntry.objects.filter(recharge__isnull=False, entry_type=LedgerEntry.ENTRY_CREDIT).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )

    total_settled = SettlementTransaction.objects.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_unsettled = (
        posted_payments.filter(settlement_transaction__isnull=True).aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )

    non_posted_ledger_count = LedgerEntry.objects.exclude(
        Q(payment__isnull=False, payment__status=Payment.STATUS_LEDGER_POSTED)
        | Q(recharge__isnull=False, recharge__status=WalletRecharge.STATUS_COMPLETED)
    ).count()

    ledger_balanced = total_debits == total_credits
    payments_matched = (
        total_posted == payment_credits
        and total_recharged == recharge_credits
        and total_posted == total_merchant_payable
        and total_posted == (total_settled + total_unsettled)
        and non_posted_ledger_count == 0
    )

    checks = [
        {
            'name': 'Double-Entry Ledger Balance (Debits == Credits)',
            'expected': f'{total_debits:.2f}',
            'actual': f'{total_credits:.2f}',
            'passed': ledger_balanced,
            'status': 'BALANCED' if ledger_balanced else 'UNBALANCED',
            'issue': '' if ledger_balanced else f'Debit total ({total_debits:.2f}) does not equal credit total ({total_credits:.2f}).',
        },
        {
            'name': 'Ledger Payment Credits Match Posted Payments',
            'expected': f'{total_posted:.2f}',
            'actual': f'{payment_credits:.2f}',
            'passed': total_posted == payment_credits,
            'status': 'MATCHED' if total_posted == payment_credits else 'MISMATCH',
            'issue': '' if total_posted == payment_credits else f'Posted payments ({total_posted:.2f}) differ from payment ledger credits ({payment_credits:.2f}).',
        },
        {
            'name': 'Ledger Recharge Credits Match Completed Recharges',
            'expected': f'{total_recharged:.2f}',
            'actual': f'{recharge_credits:.2f}',
            'passed': total_recharged == recharge_credits,
            'status': 'MATCHED' if total_recharged == recharge_credits else 'MISMATCH',
            'issue': '' if total_recharged == recharge_credits else f'Completed recharges ({total_recharged:.2f}) differ from recharge ledger credits ({recharge_credits:.2f}).',
        },
        {
            'name': 'Merchant Payable Matches Posted Payments',
            'expected': f'{total_posted:.2f}',
            'actual': f'{total_merchant_payable:.2f}',
            'passed': total_posted == total_merchant_payable,
            'status': 'MATCHED' if total_posted == total_merchant_payable else 'MISMATCH',
            'issue': '' if total_posted == total_merchant_payable else f'Merchant payables ({total_merchant_payable:.2f}) differ from posted payments ({total_posted:.2f}).',
        },
        {
            'name': 'Settled + Unsettled Equals Posted Payments',
            'expected': f'{total_posted:.2f}',
            'actual': f'{(total_settled + total_unsettled):.2f}',
            'passed': total_posted == (total_settled + total_unsettled),
            'status': 'MATCHED' if total_posted == (total_settled + total_unsettled) else 'MISMATCH',
            'issue': '' if total_posted == (total_settled + total_unsettled) else 'Settled + unsettled totals do not match posted payments.',
        },
        {
            'name': 'Zero Ledger Postings for Pending/Failed Transactions',
            'expected': '0',
            'actual': str(non_posted_ledger_count),
            'passed': non_posted_ledger_count == 0,
            'status': 'MATCHED' if non_posted_ledger_count == 0 else 'MISMATCH',
            'issue': '' if non_posted_ledger_count == 0 else f'Found {non_posted_ledger_count} ledger entry(ies) linked to non-posted payments or recharges.',
        },
    ]

    issues = [c['issue'] for c in checks if c['issue']]

    return {
        'all_checks_passed': ledger_balanced and payments_matched,
        'overall_status': 'MATCHED' if (ledger_balanced and payments_matched) else 'MISMATCH',
        'ledger_status': 'BALANCED' if ledger_balanced else 'UNBALANCED',
        'settlement_status': 'SIMULATED_ONLY',
        'issues': issues,
        'checks': checks,
        'totals': {
            'total_customer_wallet_balance': f'{total_wallet_balance:.2f}',
            'total_merchant_payable_balance': f'{total_merchant_payable:.2f}',
            'total_posted_payments': f'{total_posted:.2f}',
            'total_pending_payments': f'{total_pending:.2f}',
            'total_failed_payments': f'{total_failed:.2f}',
            'total_ledger_debits': f'{total_debits:.2f}',
            'total_ledger_credits': f'{total_credits:.2f}',
            'total_settled_simulated': f'{total_settled:.2f}',
            'total_unsettled_posted': f'{total_unsettled:.2f}',
        },
    }


class AdminDashboardStatsView(APIView):
    """Returns operational overview metrics for the Admin portal."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        agg = Payment.objects.aggregate(
            total_count=Count('id', distinct=True),
            pending_count=Count('id', filter=Q(status=Payment.STATUS_PROVIDER_PENDING), distinct=True),
            posted_count=Count('id', filter=Q(status=Payment.STATUS_LEDGER_POSTED), distinct=True),
            failed_count=Count('id', filter=Q(status=Payment.STATUS_FAILED), distinct=True),
            unsettled_count=Count(
                'id',
                filter=Q(status=Payment.STATUS_LEDGER_POSTED, settlement_transaction__isnull=True),
                distinct=True,
            ),
            total_volume=Sum('amount'),
            pending_amount=Sum('amount', filter=Q(status=Payment.STATUS_PROVIDER_PENDING)),
            posted_amount=Sum('amount', filter=Q(status=Payment.STATUS_LEDGER_POSTED)),
            failed_amount=Sum('amount', filter=Q(status=Payment.STATUS_FAILED)),
            unsettled_amount=Sum(
                'amount',
                filter=Q(status=Payment.STATUS_LEDGER_POSTED, settlement_transaction__isnull=True),
            ),
        )

        total_wallet_balance = Wallet.objects.aggregate(total=Sum('balance'))['total'] or Decimal('0.00')
        total_merchant_payable = Merchant.objects.aggregate(total=Sum('payable_balance'))['total'] or Decimal('0.00')

        total_payment_volume = agg['total_volume'] or Decimal('0.00')
        pending_amount = agg['pending_amount'] or Decimal('0.00')
        posted_amount = agg['posted_amount'] or Decimal('0.00')
        failed_amount = agg['failed_amount'] or Decimal('0.00')
        unsettled_amount = agg['unsettled_amount'] or Decimal('0.00')

        total_debits = (
            LedgerEntry.objects.filter(entry_type=LedgerEntry.ENTRY_DEBIT).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        total_credits = (
            LedgerEntry.objects.filter(entry_type=LedgerEntry.ENTRY_CREDIT).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        total_settled = SettlementBatch.objects.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
        successful_count = agg['posted_count'] or 0

        return Response(
            {
                'stats': {
                    'total_customers': UserProfile.objects.filter(role='CUSTOMER').count(),
                    'total_merchants': Merchant.objects.count(),
                    'total_transactions': agg['total_count'] or 0,
                    'total_payment_volume': f'{total_payment_volume:.2f}',
                    'pending_count': agg['pending_count'] or 0,
                    'pending_amount': f'{pending_amount:.2f}',
                    'posted_count': successful_count,
                    'successful_payment_count': successful_count,
                    'posted_amount': f'{posted_amount:.2f}',
                    'failed_count': agg['failed_count'] or 0,
                    'failed_amount': f'{failed_amount:.2f}',
                    'unsettled_count': agg['unsettled_count'] or 0,
                    'unsettled_amount': f'{unsettled_amount:.2f}',
                    'settlement_batch_count': SettlementBatch.objects.count(),
                    'total_settled_amount': f'{total_settled:.2f}',
                    'total_wallet_balance': f'{total_wallet_balance:.2f}',
                    'total_merchant_payable': f'{total_merchant_payable:.2f}',
                    'total_debits': f'{total_debits:.2f}',
                    'total_credits': f'{total_credits:.2f}',
                    'is_ledger_balanced': total_debits == total_credits,
                    'ledger_status': 'BALANCED' if total_debits == total_credits else 'UNBALANCED',
                }
            },
            status=status.HTTP_200_OK,
        )


class AdminPaymentListView(APIView):
    """Lists payments for Admin (optionally filtered by ?status=PROVIDER_PENDING)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        status_filter = (request.query_params.get('status') or '').strip().upper()
        payments = (
            Payment.objects.select_related('customer__profile', 'merchant', 'processed_by', 'settlement_transaction__batch')
            .order_by('-created_at')
        )
        if status_filter:
            payments = payments.filter(status=status_filter)

        return Response({'payments': PaymentSerializer(payments, many=True).data}, status=status.HTTP_200_OK)


class AdminProcessPaymentView(APIView):
    """Processes a PROVIDER_PENDING payment as SUCCESS or FAILED."""

    permission_classes = [IsAdminRole]

    def post(self, request, payment_id):
        outcome = request.data.get('outcome')
        failure_reason = request.data.get('failure_reason', '')

        try:
            payment = process_payment(
                payment_id=payment_id,
                outcome=outcome,
                admin_user=request.user,
                failure_reason=failure_reason,
            )
        except InsufficientWalletBalanceError as exc:
            return Response(exc.to_response_dict(), status=status.HTTP_400_BAD_REQUEST)
        except PaymentProcessingError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        payment = (
            Payment.objects.select_related(
                'customer__profile',
                'customer__wallet',
                'merchant',
                'processed_by',
                'settlement_transaction__batch',
            )
            .get(pk=payment.pk)
        )
        customer_wallet = getattr(payment.customer, 'wallet', None)
        return Response(
            {
                'message': f'Payment {payment.reference} updated to {payment.status}.',
                'payment': PaymentSerializer(payment).data,
                'wallet_balance': f'{customer_wallet.balance:.2f}' if customer_wallet else None,
                'merchant_payable_balance': f'{payment.merchant.payable_balance:.2f}',
            },
            status=status.HTTP_200_OK,
        )


class AdminEligibleSettlementPaymentsView(APIView):
    """Lists unsettled LEDGER_POSTED payments eligible for simulated settlement."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        merchant_id = (request.query_params.get('merchant_id') or '').strip()
        payments = (
            Payment.objects.filter(
                status=Payment.STATUS_LEDGER_POSTED,
                settlement_transaction__isnull=True,
            )
            .select_related('customer__profile', 'merchant', 'processed_by')
            .order_by('created_at', 'id')
        )
        if merchant_id:
            payments = payments.filter(merchant__merchant_id=merchant_id)

        merchants = list(
            Merchant.objects.order_by('id').values('merchant_id', 'business_name', 'payable_balance')
        )
        for item in merchants:
            item['payable_balance'] = f"{item['payable_balance']:.2f}"

        return Response(
            {
                'eligible_payments': PaymentSerializer(payments, many=True).data,
                'merchants': merchants,
            },
            status=status.HTTP_200_OK,
        )


class AdminSettlementBatchListCreateView(APIView):
    """Lists simulated settlement batches and creates new settlement batches."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        batches = (
            SettlementBatch.objects.select_related('merchant', 'created_by')
            .prefetch_related('transactions__payment__customer__profile')
            .order_by('-created_at')
        )
        return Response({'batches': SettlementBatchSerializer(batches, many=True).data}, status=status.HTTP_200_OK)

    def post(self, request):
        merchant_id = request.data.get('merchant_id')
        payment_ids = request.data.get('payment_ids')
        notes = request.data.get('notes', '')

        try:
            batch = create_settlement_batch(
                admin_user=request.user,
                merchant_id=merchant_id,
                payment_ids=payment_ids,
                notes=notes,
            )
        except SettlementError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        batch = (
            SettlementBatch.objects.select_related('merchant', 'created_by')
            .prefetch_related('transactions__payment__customer__profile')
            .get(pk=batch.pk)
        )
        return Response(
            {
                'message': f'Settlement batch {batch.batch_reference} created ({batch.status}).',
                'batch': SettlementBatchSerializer(batch).data,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminReconciliationView(APIView):
    """Provides live reconciliation checks and persists reconciliation audit snapshots."""

    permission_classes = [IsAdminRole]

    def _serialize_history(self):
        records = ReconciliationRecord.objects.select_related('performed_by').order_by('-created_at')[:15]
        return [
            {
                'id': rec.id,
                'reference': rec.reference,
                'status': rec.status,
                'ledger_status': rec.ledger_status,
                'settlement_status': rec.settlement_status,
                'total_posted_payments': f'{rec.total_posted_payments:.2f}',
                'total_ledger_debits': f'{rec.total_ledger_debits:.2f}',
                'total_ledger_credits': f'{rec.total_ledger_credits:.2f}',
                'total_settled_simulated': f'{rec.total_settled_simulated:.2f}',
                'issue_details': rec.issue_details,
                'performed_by': rec.performed_by.username,
                'created_at': rec.created_at,
            }
            for rec in records
        ]

    def get(self, request):
        payload = build_reconciliation_payload()
        payload['history'] = self._serialize_history()
        return Response({'reconciliation': payload}, status=status.HTTP_200_OK)

    def post(self, request):
        payload = build_reconciliation_payload()
        totals = payload['totals']
        record = ReconciliationRecord.objects.create(
            status=payload['overall_status'],
            ledger_status=payload['ledger_status'],
            settlement_status=payload['settlement_status'],
            total_posted_payments=Decimal(totals['total_posted_payments']),
            total_ledger_debits=Decimal(totals['total_ledger_debits']),
            total_ledger_credits=Decimal(totals['total_ledger_credits']),
            total_settled_simulated=Decimal(totals['total_settled_simulated']),
            issue_details='; '.join(payload['issues']),
            performed_by=request.user,
        )
        payload['history'] = self._serialize_history()
        return Response(
            {
                'message': f'Reconciliation {record.reference} recorded ({record.status} / {record.ledger_status}).',
                'reconciliation': payload,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminAccountsListView(APIView):
    """Lists all Customer and Merchant accounts with balances and status for Admin."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        customer_profiles = (
            UserProfile.objects.filter(role='CUSTOMER')
            .select_related('user', 'user__wallet')
            .order_by('-created_at')
        )
        customers = []
        for profile in customer_profiles:
            user = profile.user
            wallet = getattr(user, 'wallet', None)
            full_name = f'{user.first_name} {user.last_name}'.strip() or user.username
            customers.append({
                'id': user.id,
                'username': user.username,
                'full_name': full_name,
                'phone': profile.phone or '—',
                'wallet_id': wallet.id if wallet else None,
                'wallet_balance': f'{wallet.balance:.2f}' if wallet else '0.00',
                'currency': wallet.currency if wallet else 'LRD',
                'status': 'ACTIVE' if user.is_active else 'INACTIVE',
                'created_at': profile.created_at,
            })

        merchant_records = (
            Merchant.objects.select_related('user')
            .order_by('-created_at')
        )
        merchants = []
        for merchant in merchant_records:
            user = merchant.user
            merchants.append({
                'id': merchant.id,
                'merchant_id': merchant.merchant_id,
                'merchant_name': merchant.business_name,
                'username': user.username,
                'payable_balance': f'{merchant.payable_balance:.2f}',
                'currency': 'LRD',
                'status': 'ACTIVE' if user.is_active else 'INACTIVE',
                'created_at': merchant.created_at,
            })

        return Response(
            {
                'customers': customers,
                'merchants': merchants,
            },
            status=status.HTTP_200_OK,
        )


class AdminRechargeListView(APIView):
    """Read-only view for Admin to inspect all wallet recharge transactions."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        status_filter = (request.query_params.get('status') or '').strip().upper()
        recharges = (
            WalletRecharge.objects.select_related('user__profile')
            .order_by('-created_at')
        )
        if status_filter:
            recharges = recharges.filter(status=status_filter)

        all_recharges = WalletRecharge.objects.all()
        completed_qs = all_recharges.filter(status=WalletRecharge.STATUS_COMPLETED)
        failed_qs = all_recharges.filter(status=WalletRecharge.STATUS_FAILED)
        created_qs = all_recharges.filter(status=WalletRecharge.STATUS_CREATED)

        completed_amount = completed_qs.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

        return Response(
            {
                'recharges': WalletRechargeSerializer(recharges, many=True).data,
                'summary': {
                    'total_count': all_recharges.count(),
                    'completed_count': completed_qs.count(),
                    'completed_amount': f'{completed_amount:.2f}',
                    'failed_count': failed_qs.count(),
                    'created_count': created_qs.count(),
                },
            },
            status=status.HTTP_200_OK,
        )
