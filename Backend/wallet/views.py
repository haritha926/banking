from django.conf import settings
from django.db.models import Count, Q, Sum
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Merchant
from accounts.permissions import IsCustomer
from payments.models import Payment

from .models import Wallet, WalletRecharge
from .serializers import (
    CreateRechargeOrderSerializer,
    WalletRechargeSerializer,
    WalletSerializer,
)
from .services import (
    DuplicateRechargeError,
    RechargeError,
    create_recharge_order,
    handle_sandbox_gateway_callback,
    verify_and_credit_recharge,
    verify_gateway_webhook,
)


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

        agg = Payment.objects.filter(customer=request.user).aggregate(
            total_count=Count('id', distinct=True),
            pending_count=Count('id', filter=Q(status=Payment.STATUS_PROVIDER_PENDING), distinct=True),
            posted_count=Count('id', filter=Q(status=Payment.STATUS_LEDGER_POSTED), distinct=True),
            failed_count=Count('id', filter=Q(status=Payment.STATUS_FAILED), distinct=True),
            pending_amount=Sum('amount', filter=Q(status=Payment.STATUS_PROVIDER_PENDING)),
            posted_amount=Sum('amount', filter=Q(status=Payment.STATUS_LEDGER_POSTED)),
        )
        pending_total = agg['pending_amount'] or 0
        posted_total = agg['posted_amount'] or 0

        merchants = list(
            Merchant.objects.order_by('id').values('merchant_id', 'business_name')
        )

        data = WalletSerializer(wallet).data
        data['full_name'] = f"{request.user.first_name} {request.user.last_name}".strip() or request.user.username
        data['merchants'] = merchants
        data['gateway_mode'] = settings.PAYMENT_GATEWAY_MODE
        data['summary'] = {
            'total_count': agg['total_count'] or 0,
            'pending_count': agg['pending_count'] or 0,
            'posted_count': agg['posted_count'] or 0,
            'successful_payment_count': agg['posted_count'] or 0,
            'failed_count': agg['failed_count'] or 0,
            'pending_amount': f"{pending_total:.2f}",
            'posted_amount': f"{posted_total:.2f}",
        }
        return Response(data, status=status.HTTP_200_OK)


class CustomerRechargeListView(APIView):
    """Lists the authenticated customer's wallet recharge history."""

    permission_classes = [IsCustomer]

    def get(self, request):
        recharges = (
            WalletRecharge.objects.filter(user=request.user)
            .select_related('user__profile')
            .order_by('-created_at')
        )
        return Response(
            {'recharges': WalletRechargeSerializer(recharges, many=True).data},
            status=status.HTTP_200_OK,
        )


class CreateRechargeOrderView(APIView):
    """Creates a backend payment gateway order for adding money to the customer wallet."""

    permission_classes = [IsCustomer]

    def post(self, request):
        serializer = CreateRechargeOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            recharge = create_recharge_order(
                customer=request.user,
                amount=serializer.validated_data['amount'],
            )
        except RechargeError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        response_payload = {
            'message': 'Recharge order created. Complete payment gateway verification to credit wallet.',
            'recharge': WalletRechargeSerializer(recharge).data,
            'gateway_mode': recharge.gateway,
            'amount_minor_units': int((recharge.amount * 100)),
        }
        if recharge.gateway == WalletRecharge.GATEWAY_RAZORPAY:
            response_payload['razorpay_key_id'] = settings.RAZORPAY_KEY_ID

        return Response(response_payload, status=status.HTTP_201_CREATED)


class VerifyRechargePaymentView(APIView):
    """Verifies gateway payment signature on the backend before crediting the customer wallet."""

    permission_classes = [IsCustomer]

    def post(self, request):
        order_id = (
            request.data.get('razorpay_order_id') or request.data.get('order_id') or ''
        ).strip()
        payment_id = (
            request.data.get('razorpay_payment_id') or request.data.get('payment_id') or ''
        ).strip()
        signature = (
            request.data.get('razorpay_signature') or request.data.get('signature') or ''
        ).strip()

        try:
            recharge, wallet = verify_and_credit_recharge(
                customer=request.user,
                order_id=order_id,
                payment_id=payment_id,
                signature=signature,
            )
        except DuplicateRechargeError as exc:
            return Response({'detail': str(exc), 'already_credited': True}, status=status.HTTP_400_BAD_REQUEST)
        except RechargeError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                'message': f'Wallet credited with {recharge.amount} {recharge.currency}.',
                'recharge': WalletRechargeSerializer(recharge).data,
                'wallet_balance': f'{wallet.balance:.2f}',
            },
            status=status.HTTP_200_OK,
        )


class SandboxGatewayCallbackView(APIView):
    """Simulates a signed gateway provider callback when PAYMENT_GATEWAY_MODE=SANDBOX."""

    permission_classes = [IsCustomer]

    def post(self, request):
        order_id = (request.data.get('order_id') or '').strip()
        outcome = request.data.get('outcome')
        failure_reason = request.data.get('failure_reason', '')

        try:
            recharge, wallet = handle_sandbox_gateway_callback(
                customer=request.user,
                order_id=order_id,
                outcome=outcome,
                failure_reason=failure_reason,
            )
        except DuplicateRechargeError as exc:
            return Response({'detail': str(exc), 'already_credited': True}, status=status.HTTP_400_BAD_REQUEST)
        except RechargeError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if recharge.status == WalletRecharge.STATUS_FAILED:
            return Response(
                {
                    'detail': recharge.failure_reason or 'Payment failed at gateway. Wallet balance was not changed.',
                    'recharge': WalletRechargeSerializer(recharge).data,
                    'wallet_balance': f'{wallet.balance:.2f}',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'message': f'Payment verified! Wallet credited with {recharge.amount} {recharge.currency}.',
                'recharge': WalletRechargeSerializer(recharge).data,
                'wallet_balance': f'{wallet.balance:.2f}',
            },
            status=status.HTTP_200_OK,
        )


class RechargeWebhookView(APIView):
    """Receives signed payment gateway webhooks and updates recharge status idempotently."""

    permission_classes = [AllowAny]

    def post(self, request):
        signature = (
            request.headers.get('X-Razorpay-Signature')
            or request.headers.get('X-Gateway-Signature')
            or ''
        )
        try:
            recharge, already_processed = verify_gateway_webhook(
                raw_body=request.body,
                signature_header=signature,
            )
        except RechargeError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                'status': recharge.status,
                'reference': recharge.reference,
                'already_processed': already_processed,
            },
            status=status.HTTP_200_OK,
        )
