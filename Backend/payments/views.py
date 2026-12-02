from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer

from .models import Payment
from .serializers import CreateCustomerPaymentSerializer, PaymentSerializer
from .services import (
    InsufficientWalletBalanceError,
    PaymentProcessingError,
    initiate_customer_payment,
)


class CustomerPaymentListCreateView(APIView):
    """Lists customer payment history and submits new PROVIDER_PENDING payments."""

    permission_classes = [IsCustomer]

    def get(self, request):
        payments = (
            Payment.objects.filter(customer=request.user)
            .select_related('customer__profile', 'merchant', 'processed_by', 'settlement_transaction__batch')
            .order_by('-created_at')
        )
        serializer = PaymentSerializer(payments, many=True)
        return Response({'payments': serializer.data}, status=status.HTTP_200_OK)

    def post(self, request):
        data = request.data.copy()
        if isinstance(data.get('category'), str):
            data['category'] = data['category'].strip().upper()

        serializer = CreateCustomerPaymentSerializer(data=data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        try:
            payment = initiate_customer_payment(
                customer=request.user,
                category=serializer.validated_data['category'],
                amount=serializer.validated_data['amount'],
                description=serializer.validated_data.get('description', ''),
                merchant_id=serializer.validated_data.get('merchant_id', ''),
            )
        except InsufficientWalletBalanceError as exc:
            return Response(exc.to_response_dict(), status=status.HTTP_400_BAD_REQUEST)
        except PaymentProcessingError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                'message': 'Payment submitted and awaiting admin processing.',
                'payment': PaymentSerializer(payment).data,
            },
            status=status.HTTP_201_CREATED,
        )
