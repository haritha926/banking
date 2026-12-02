import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ledger.models import LedgerEntry

from .models import Wallet, WalletRecharge


class RechargeError(Exception):
    """Raised when a wallet recharge order or verification fails."""


class DuplicateRechargeError(RechargeError):
    """Raised when a completed recharge callback is replayed."""


def get_gateway_secret(gateway):
    if gateway == WalletRecharge.GATEWAY_RAZORPAY:
        return settings.RAZORPAY_KEY_SECRET
    return settings.PAYMENT_GATEWAY_SECRET or f'{settings.SECRET_KEY}:gateway-hmac'


def compute_gateway_signature(order_id, payment_id, secret):
    """Computes Razorpay-compatible HMAC-SHA256 signature for order_id|payment_id."""
    payload = f'{order_id}|{payment_id}'.encode('utf-8')
    return hmac.new(secret.encode('utf-8'), payload, hashlib.sha256).hexdigest()


def _create_razorpay_order(*, amount, currency, receipt):
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise RechargeError('Razorpay API credentials are not configured on the server.')

    minor_units = int((amount * Decimal('100')).quantize(Decimal('1')))
    body = json.dumps({
        'amount': minor_units,
        'currency': currency,
        'receipt': receipt,
    }).encode('utf-8')

    creds = f'{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}'.encode('utf-8')
    auth_header = 'Basic ' + base64.b64encode(creds).decode('ascii')
    req = urllib.request.Request(
        'https://api.razorpay.com/v1/orders',
        data=body,
        headers={
            'Content-Type': 'application/json',
            'Authorization': auth_header,
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
            return payload['id']
    except (urllib.error.HTTPError, urllib.error.URLError, KeyError, json.JSONDecodeError) as exc:
        raise RechargeError('Unable to create payment order with Razorpay gateway.') from exc


@transaction.atomic
def create_recharge_order(*, customer, amount):
    """Creates a backend-tracked WalletRecharge order in CREATED status."""
    wallet = Wallet.objects.select_for_update().filter(user=customer).first()
    if wallet is None:
        raise RechargeError('Customer wallet not found.')

    normalized_amount = Decimal(amount).quantize(Decimal('0.01'))
    if normalized_amount <= Decimal('0.00'):
        raise RechargeError('Recharge amount must be greater than zero.')
    if normalized_amount > Decimal('1000000.00'):
        raise RechargeError('Recharge amount exceeds single transaction limit.')

    gateway = (
        WalletRecharge.GATEWAY_RAZORPAY
        if settings.PAYMENT_GATEWAY_MODE == WalletRecharge.GATEWAY_RAZORPAY
        else WalletRecharge.GATEWAY_SANDBOX
    )

    recharge_ref = f'RCH-{uuid.uuid4().hex[:12].upper()}'
    if gateway == WalletRecharge.GATEWAY_RAZORPAY:
        gateway_order_id = _create_razorpay_order(
            amount=normalized_amount,
            currency=wallet.currency,
            receipt=recharge_ref,
        )
    else:
        gateway_order_id = f'order_sbx_{uuid.uuid4().hex[:14]}'

    return WalletRecharge.objects.create(
        reference=recharge_ref,
        user=customer,
        wallet=wallet,
        amount=normalized_amount,
        currency=wallet.currency,
        gateway=gateway,
        gateway_order_id=gateway_order_id,
        status=WalletRecharge.STATUS_CREATED,
    )


@transaction.atomic
def mark_recharge_failed(*, order_id, customer=None, failure_reason='Payment failed or cancelled at gateway.'):
    """Marks a CREATED recharge order as FAILED without crediting the wallet."""
    recharge = (
        WalletRecharge.objects.select_for_update()
        .filter(gateway_order_id=order_id)
        .first()
    )
    if recharge is None:
        raise RechargeError('Recharge order not found.')
    if customer is not None and recharge.user_id != customer.id:
        raise RechargeError('You do not have permission to access this recharge order.')
    if recharge.status == WalletRecharge.STATUS_COMPLETED:
        raise DuplicateRechargeError(
            f'Duplicate callback blocked: recharge {recharge.reference} has already been credited.'
        )

    recharge.status = WalletRecharge.STATUS_FAILED
    recharge.failure_reason = (failure_reason or '').strip() or 'Payment failed or cancelled at gateway.'
    recharge.save(update_fields=['status', 'failure_reason', 'updated_at'])
    return recharge


@transaction.atomic
def _apply_verified_recharge_credit(*, order_id, payment_id, signature, customer=None):
    """Verifies signature, prevents duplicate credits, credits wallet, and posts double-entry ledger."""
    recharge = (
        WalletRecharge.objects.select_for_update()
        .select_related('user', 'wallet')
        .filter(gateway_order_id=order_id)
        .first()
    )
    if recharge is None:
        raise RechargeError('Recharge order not found.')
    if customer is not None and recharge.user_id != customer.id:
        raise RechargeError('You do not have permission to verify this recharge order.')

    if recharge.status == WalletRecharge.STATUS_COMPLETED:
        raise DuplicateRechargeError(
            f'Duplicate callback blocked: recharge {recharge.reference} has already been credited.'
        )
    if recharge.status == WalletRecharge.STATUS_FAILED:
        raise RechargeError(
            f'Recharge {recharge.reference} already failed ({recharge.failure_reason}). Please create a new order.'
        )

    if not payment_id or not signature:
        raise RechargeError('Payment ID and cryptographic signature are required for verification.')

    secret = get_gateway_secret(recharge.gateway)
    expected_signature = compute_gateway_signature(order_id, payment_id, secret)
    if not hmac.compare_digest(expected_signature, signature.strip()):
        raise RechargeError('Invalid payment signature. Wallet was not credited.')

    if WalletRecharge.objects.filter(gateway_payment_id=payment_id).exclude(pk=recharge.pk).exists():
        raise DuplicateRechargeError('This gateway payment ID has already been used.')

    wallet = Wallet.objects.select_for_update().get(pk=recharge.wallet_id)
    wallet.balance = (wallet.balance + recharge.amount).quantize(Decimal('0.01'))
    wallet.save(update_fields=['balance', 'updated_at'])

    recharge.gateway_payment_id = payment_id
    recharge.gateway_signature = signature.strip()
    recharge.status = WalletRecharge.STATUS_COMPLETED
    recharge.failure_reason = ''
    recharge.verified_at = timezone.now()
    recharge.save(
        update_fields=[
            'gateway_payment_id',
            'gateway_signature',
            'status',
            'failure_reason',
            'verified_at',
            'updated_at',
        ]
    )

    LedgerEntry.objects.create(
        recharge=recharge,
        account_type=LedgerEntry.ACCOUNT_GATEWAY_CLEARING,
        account_reference=recharge.gateway_order_id,
        entry_type=LedgerEntry.ENTRY_DEBIT,
        amount=recharge.amount,
        description=f'Wallet recharge clearing debit ({recharge.reference})',
    )
    LedgerEntry.objects.create(
        recharge=recharge,
        account_type=LedgerEntry.ACCOUNT_CUSTOMER_WALLET,
        account_reference=recharge.user.username,
        entry_type=LedgerEntry.ENTRY_CREDIT,
        amount=recharge.amount,
        description=f'Wallet recharge credit ({recharge.reference})',
    )

    return recharge, wallet


def verify_and_credit_recharge(*, order_id, payment_id, signature, customer=None):
    """
    Verifies a gateway payment signature and credits the wallet atomically.
    If signature verification fails on a CREATED order, persists FAILED status outside the rolled-back credit tx.
    """
    try:
        return _apply_verified_recharge_credit(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
            customer=customer,
        )
    except RechargeError as exc:
        if 'Invalid payment signature' in str(exc):
            try:
                mark_recharge_failed(
                    order_id=order_id,
                    customer=customer,
                    failure_reason='Invalid payment gateway signature.',
                )
            except RechargeError:
                pass
        raise


def handle_sandbox_gateway_callback(*, customer, order_id, outcome, failure_reason=''):
    """
    Simulates the external gateway callback ONLY when PAYMENT_GATEWAY_MODE is SANDBOX.
    Still signs and verifies through the exact same HMAC-SHA256 verification path.
    """
    if settings.PAYMENT_GATEWAY_MODE != WalletRecharge.GATEWAY_SANDBOX:
        raise RechargeError('Sandbox gateway callback is disabled when live/test Razorpay mode is active.')

    normalized_outcome = (outcome or '').strip().upper()
    if normalized_outcome not in ('SUCCESS', 'FAILED'):
        raise RechargeError("Gateway outcome must be 'SUCCESS' or 'FAILED'.")

    if normalized_outcome == 'FAILED':
        recharge = mark_recharge_failed(
            order_id=order_id,
            customer=customer,
            failure_reason=failure_reason or 'Payment declined or cancelled by user.',
        )
        wallet = Wallet.objects.get(pk=recharge.wallet_id)
        return recharge, wallet

    payment_id = f'pay_sbx_{uuid.uuid4().hex[:14]}'
    signature = compute_gateway_signature(
        order_id,
        payment_id,
        get_gateway_secret(WalletRecharge.GATEWAY_SANDBOX),
    )
    return verify_and_credit_recharge(
        order_id=order_id,
        payment_id=payment_id,
        signature=signature,
        customer=customer,
    )


def verify_gateway_webhook(*, raw_body, signature_header):
    """Verifies a signed gateway webhook payload and processes completion/failure idempotently."""
    webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET or get_gateway_secret(WalletRecharge.GATEWAY_SANDBOX)
    expected = hmac.new(webhook_secret.encode('utf-8'), raw_body, hashlib.sha256).hexdigest()
    if not signature_header or not hmac.compare_digest(expected, signature_header.strip()):
        raise RechargeError('Invalid webhook signature.')

    try:
        payload = json.loads(raw_body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RechargeError('Invalid JSON webhook payload.') from exc

    event = payload.get('event', '')
    payment_entity = payload.get('payload', {}).get('payment', {}).get('entity', {})
    order_id = payment_entity.get('order_id') or payload.get('order_id')
    payment_id = payment_entity.get('id') or payload.get('payment_id')

    if not order_id:
        raise RechargeError('Missing order_id in webhook payload.')

    if event in ('payment.failed', 'recharge.failed'):
        try:
            recharge = mark_recharge_failed(
                order_id=order_id,
                failure_reason=payment_entity.get('error_description') or 'Gateway reported payment failure.',
            )
            return recharge, False
        except DuplicateRechargeError:
            recharge = WalletRecharge.objects.get(gateway_order_id=order_id)
            return recharge, True

    if event in ('payment.captured', 'order.paid', 'recharge.completed'):
        if not payment_id:
            raise RechargeError('Missing payment_id in webhook payload.')
        recharge = WalletRecharge.objects.filter(gateway_order_id=order_id).first()
        if recharge is None:
            raise RechargeError('Recharge order not found.')
        if recharge.status == WalletRecharge.STATUS_COMPLETED:
            return recharge, True
        internal_sig = compute_gateway_signature(order_id, payment_id, get_gateway_secret(recharge.gateway))
        recharge, _ = verify_and_credit_recharge(
            order_id=order_id,
            payment_id=payment_id,
            signature=internal_sig,
        )
        return recharge, False

    raise RechargeError(f'Unsupported webhook event: {event}')
