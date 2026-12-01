from decimal import Decimal

from django.db import transaction

from accounts.models import Merchant
from payments.models import Payment

from .models import SettlementBatch, SettlementTransaction


class SettlementError(Exception):
    """Raised when a settlement batch cannot be created."""


@transaction.atomic
def create_settlement_batch(*, admin_user, merchant_id=None, payment_ids=None, notes=''):
    """
    Creates a simulated settlement batch from unsettled LEDGER_POSTED payments.

    Enforces:
    - Only LEDGER_POSTED payments are eligible.
    - A payment cannot be included in more than one settlement batch.
    - Batch status is always SETTLEMENT_SIMULATED_ONLY.
    """
    if merchant_id:
        merchant = Merchant.objects.select_for_update().filter(merchant_id=merchant_id).first()
    else:
        merchant = Merchant.objects.select_for_update().order_by('id').first()

    if merchant is None:
        raise SettlementError('Merchant account not found.')

    if payment_ids is not None:
        if not isinstance(payment_ids, list) or len(payment_ids) == 0:
            raise SettlementError('Please select at least one eligible payment to settle.')

        for raw_id in payment_ids:
            if isinstance(raw_id, bool) or not isinstance(raw_id, int) or raw_id <= 0:
                raise SettlementError('Invalid payment ID provided. Payment IDs must be positive integers.')

        unique_ids = list(dict.fromkeys(payment_ids))
        locked_payments = list(
            Payment.objects.select_for_update()
            .filter(id__in=unique_ids)
            .order_by('id')
        )

        if len(locked_payments) != len(unique_ids):
            raise SettlementError('One or more selected payments could not be found.')

        already_settled = {
            st.payment_id: st.batch.batch_reference
            for st in SettlementTransaction.objects.select_related('batch').filter(payment_id__in=unique_ids)
        }

        for payment in locked_payments:
            if payment.merchant_id != merchant.id:
                raise SettlementError(
                    f'Payment {payment.reference} does not belong to merchant {merchant.merchant_id}.'
                )
            if payment.status != Payment.STATUS_LEDGER_POSTED:
                raise SettlementError(
                    f'Payment {payment.reference} is {payment.status}. Only LEDGER_POSTED payments can be settled.'
                )
            if payment.id in already_settled:
                raise SettlementError(
                    f'Duplicate settlement blocked: payment {payment.reference} is already in batch '
                    f'{already_settled[payment.id]}.'
                )

        eligible_payments = locked_payments
    else:
        eligible_payments = list(
            Payment.objects.select_for_update()
            .filter(
                merchant=merchant,
                status=Payment.STATUS_LEDGER_POSTED,
                settlement_transaction__isnull=True,
            )
            .order_by('created_at', 'id')
        )

    if not eligible_payments:
        raise SettlementError('No eligible unsettled LEDGER_POSTED payments found for this merchant.')

    total_amount = sum((p.amount for p in eligible_payments), Decimal('0.00')).quantize(Decimal('0.01'))

    batch = SettlementBatch.objects.create(
        merchant=merchant,
        total_amount=total_amount,
        transaction_count=len(eligible_payments),
        status=SettlementBatch.STATUS_SIMULATED_ONLY,
        created_by=admin_user,
        notes=(notes or '').strip() or 'Simulated settlement batch (no bank transfer executed)',
    )

    SettlementTransaction.objects.bulk_create([
        SettlementTransaction(
            batch=batch,
            payment=payment,
            amount=payment.amount,
        )
        for payment in eligible_payments
    ])

    return batch
