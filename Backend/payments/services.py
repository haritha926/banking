from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounts.models import Merchant
from ledger.models import LedgerEntry
from wallet.models import Wallet

from .models import Payment


class PaymentProcessingError(Exception):
    """Raised when a payment cannot be initiated or processed."""


class InsufficientWalletBalanceError(PaymentProcessingError):
    """Raised when the customer's wallet balance is less than the payment amount."""

    def __init__(self, *, available_balance, required_amount, currency='LRD'):
        self.available_balance = Decimal(available_balance).quantize(Decimal('0.01'))
        self.required_amount = Decimal(required_amount).quantize(Decimal('0.01'))
        self.shortfall_amount = (self.required_amount - self.available_balance).quantize(Decimal('0.01'))
        self.currency = currency or 'LRD'

        avail_str = self._fmt(self.available_balance)
        req_str = self._fmt(self.required_amount)
        short_str = self._fmt(self.shortfall_amount)
        self.title = 'Insufficient Wallet Balance'
        self.detail = (
            f'Your wallet balance is {avail_str}, but this payment requires {req_str}. '
            f'Please add {short_str} to your wallet to complete this payment.'
        )
        super().__init__(self.detail)

    def _fmt(self, value):
        if self.currency == 'INR':
            return f'₹{value:,.2f}'
        if self.currency == 'USD':
            return f'${value:,.2f}'
        return f'{value:,.2f} {self.currency}'

    def to_response_dict(self):
        return {
            'code': 'INSUFFICIENT_BALANCE',
            'title': self.title,
            'detail': self.detail,
            'available_balance': f'{self.available_balance:.2f}',
            'required_amount': f'{self.required_amount:.2f}',
            'shortfall_amount': f'{self.shortfall_amount:.2f}',
            'currency': self.currency,
        }


@transaction.atomic
def initiate_customer_payment(*, customer, category, amount, description='', merchant_id=''):
    """
    Validates wallet balance under a database row lock and creates a PROVIDER_PENDING payment.
    """
    wallet = Wallet.objects.select_for_update().filter(user=customer).first()
    if wallet is None:
        raise PaymentProcessingError('Customer wallet not found.')

    normalized_amount = Decimal(amount).quantize(Decimal('0.01'))
    if normalized_amount <= Decimal('0.00'):
        raise PaymentProcessingError('Payment amount must be greater than zero.')

    if wallet.balance < normalized_amount:
        raise InsufficientWalletBalanceError(
            available_balance=wallet.balance,
            required_amount=normalized_amount,
            currency=wallet.currency,
        )

    merchant_code = (merchant_id or '').strip()
    if merchant_code:
        merchant = (
            Merchant.objects.select_related('user__profile').filter(merchant_id=merchant_code).first()
            or Merchant.objects.select_related('user__profile').filter(merchant_id__iexact=merchant_code).first()
        )
    else:
        merchant = (
            Merchant.objects.select_related('user__profile')
            .filter(user__is_active=True, user__profile__role='MERCHANT')
            .order_by('id')
            .first()
        )

    if merchant is None:
        raise PaymentProcessingError('Target merchant account not found.')

    merchant_profile = getattr(merchant.user, 'profile', None)
    if not merchant.user.is_active or merchant_profile is None or merchant_profile.role != 'MERCHANT':
        raise PaymentProcessingError('Target merchant account is inactive.')

    clean_description = (description or '').strip() or f'{category.title()} bill payment'

    return Payment.objects.create(
        customer=customer,
        merchant=merchant,
        category=category,
        amount=normalized_amount,
        status=Payment.STATUS_PROVIDER_PENDING,
        description=clean_description,
    )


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

    if LedgerEntry.objects.filter(payment=payment).exists():
        raise PaymentProcessingError(
            f'Duplicate ledger posting blocked for payment {payment.reference}.'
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
        raise InsufficientWalletBalanceError(
            available_balance=wallet.balance,
            required_amount=payment.amount,
            currency=wallet.currency,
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
