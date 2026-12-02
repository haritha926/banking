from decimal import Decimal

from rest_framework import serializers

from accounts.models import Merchant

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    customer_phone = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    merchant_id = serializers.CharField(source='merchant.merchant_id', read_only=True)
    merchant_name = serializers.CharField(source='merchant.business_name', read_only=True)
    processed_by_username = serializers.CharField(source='processed_by.username', read_only=True, default=None)
    is_settled = serializers.SerializerMethodField()
    settlement_batch_reference = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            'id',
            'reference',
            'category',
            'amount',
            'status',
            'description',
            'failure_reason',
            'customer_phone',
            'customer_name',
            'merchant_id',
            'merchant_name',
            'processed_by_username',
            'processed_at',
            'is_settled',
            'settlement_batch_reference',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

    def get_customer_phone(self, obj):
        profile = getattr(obj.customer, 'profile', None)
        return profile.phone if profile else None

    def get_customer_name(self, obj):
        return f'{obj.customer.first_name} {obj.customer.last_name}'.strip() or obj.customer.username

    def get_is_settled(self, obj):
        return hasattr(obj, 'settlement_transaction')

    def get_settlement_batch_reference(self, obj):
        if hasattr(obj, 'settlement_transaction'):
            return obj.settlement_transaction.batch.batch_reference
        return None


class CreateCustomerPaymentSerializer(serializers.Serializer):
    """Validates a customer's new Food or Water payment input fields."""

    category = serializers.ChoiceField(choices=Payment.CATEGORY_CHOICES)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    description = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    merchant_id = serializers.CharField(max_length=50, required=False, allow_blank=True)

    def validate_amount(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError('Payment amount must be greater than zero.')
        return value.quantize(Decimal('0.01'))

    def validate_merchant_id(self, value):
        merchant_code = (value or '').strip()
        if merchant_code:
            merchant = (
                Merchant.objects.filter(merchant_id=merchant_code).first()
                or Merchant.objects.filter(merchant_id__iexact=merchant_code).first()
            )
            if merchant is None:
                raise serializers.ValidationError('Target merchant account not found.')
            return merchant.merchant_id
        return merchant_code
