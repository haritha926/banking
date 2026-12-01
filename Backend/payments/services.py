from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounts.models import Merchant
from ledger.models import LedgerEntry
from wallet.models import Wallet

from .models import Payment


class PaymentProcessingError(Exception):
    """Raised when a payment cannot be processed."""


@transaction.atomic
def process_payment(*, payment_id, outcome, admin_user, failure_reason=''):
    """
    Processes a PROVIDER_PENDING payment atomically as SUCCESS or FAILED.

    - SUCCESS: posts LEDGER_POSTED, debits customer wallet, credits merchant payable,
      and creates balanced DEBIT and CREDIT ledger entries.
    - FAILED: marks FAILED without touching balances or creating ledger postings.
    """
    try:
        payment = (
            Payment.objects.select_for_update()
            .select_related('customer', 'merchant')
            .get(pk=payment_id)
        )
    except Payment.DoesNotExist as exc:
        raise PaymentProcessingError('Payment not found.') from exc

    if payment.status != Payment.STATUS_PROVIDER_PENDING:
        raise PaymentProcessingError(
            f'Duplicate processing blocked: payment {payment.reference} is already {payment.status}.'
        )

    normalized_outcome = (outcome or '').strip().upper()
    if normalized_outcome not in ('SUCCESS', 'FAILED'):
        raise PaymentProcessingError("Outcome must be either 'SUCCESS' or 'FAILED'.")

    if normalized_outcome == 'FAILED':
        payment.status = Payment.STATUS_FAILED
        payment.failure_reason = (failure_reason or '').strip() or 'Marked as failed by operations admin.'
        payment.processed_by = admin_user
        payment.processed_at = timezone.now()
        payment.save(update_fields=['status', 'failure_reason', 'processed_by', 'processed_at', 'updated_at'])
        return payment

    # Lock wallet and merchant rows in consistent order before updating balances
    wallet = Wallet.objects.select_for_update().filter(user=payment.customer).first()
    if wallet is None:
        raise PaymentProcessingError('Customer wallet does not exist.')

    merchant = Merchant.objects.select_for_update().get(pk=payment.merchant_id)

    if wallet.balance < payment.amount:
        raise PaymentProcessingError(
            f'Insufficient wallet balance ({wallet.balance}) for payment {payment.amount}.'
        )

    wallet.balance = (wallet.balance - payment.amount).quantize(Decimal('0.01'))
    wallet.save(update_fields=['balance', 'updated_at'])

    merchant.payable_balance = (merchant.payable_balance + payment.amount).quantize(Decimal('0.01'))
    merchant.save(update_fields=['payable_balance', 'updated_at'])

    payment.status = Payment.STATUS_LEDGER_POSTED
    payment.failure_reason = ''
    payment.processed_by = admin_user
    payment.processed_at = timezone.now()
    payment.save(update_fields=['status', 'failure_reason', 'processed_by', 'processed_at', 'updated_at'])

    LedgerEntry.objects.create(
        payment=payment,
        account_type=LedgerEntry.ACCOUNT_CUSTOMER_WALLET,
        account_reference=payment.customer.username,
        entry_type=LedgerEntry.ENTRY_DEBIT,
        amount=payment.amount,
        description=f'{payment.get_category_display()} payment debit ({payment.reference})',
    )
    LedgerEntry.objects.create(
        payment=payment,
        account_type=LedgerEntry.ACCOUNT_MERCHANT_PAYABLE,
        account_reference=merchant.merchant_id,
        entry_type=LedgerEntry.ENTRY_CREDIT,
        amount=payment.amount,
        description=f'{payment.get_category_display()} payment credit ({payment.reference})',
    )

    return payment
