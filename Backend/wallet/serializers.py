from decimal import Decimal

from rest_framework import serializers

from .models import Wallet, WalletRecharge


class WalletSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    phone = serializers.CharField(source='user.profile.phone', read_only=True)

    class Meta:
        model = Wallet
        fields = ['id', 'username', 'phone', 'balance', 'currency', 'created_at', 'updated_at']
        read_only_fields = fields


class WalletRechargeSerializer(serializers.ModelSerializer):
    customer_username = serializers.CharField(source='user.username', read_only=True)
    customer_name = serializers.SerializerMethodField()
    customer_phone = serializers.CharField(source='user.profile.phone', read_only=True)

    class Meta:
        model = WalletRecharge
        fields = [
            'id',
            'reference',
            'customer_username',
            'customer_name',
            'customer_phone',
            'amount',
            'currency',
            'gateway',
            'gateway_order_id',
            'gateway_payment_id',
            'status',
            'failure_reason',
            'verified_at',
            'created_at',
        ]
        read_only_fields = fields

    def get_customer_name(self, obj):
        return f'{obj.user.first_name} {obj.user.last_name}'.strip() or obj.user.username


class CreateRechargeOrderSerializer(serializers.Serializer):
    """Validates a customer's request to create a wallet recharge order."""

    amount = serializers.DecimalField(max_digits=14, decimal_places=2)

    def validate_amount(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError('Recharge amount must be greater than zero.')
        if value > Decimal('1000000.00'):
            raise serializers.ValidationError('Recharge amount cannot exceed 1,000,000.00.')
        return value.quantize(Decimal('0.01'))
