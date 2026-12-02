from rest_framework import serializers

from .models import SettlementBatch, SettlementTransaction


class SettlementTransactionSerializer(serializers.ModelSerializer):
    payment_id = serializers.IntegerField(source='payment.id', read_only=True)
    payment_reference = serializers.CharField(source='payment.reference', read_only=True)
    category = serializers.CharField(source='payment.category', read_only=True)
    customer_phone = serializers.SerializerMethodField()
    payment_created_at = serializers.DateTimeField(source='payment.created_at', read_only=True)

    def get_customer_phone(self, obj):
        profile = getattr(obj.payment.customer, 'profile', None)
        return profile.phone if profile else None

    class Meta:
        model = SettlementTransaction
        fields = [
            'id',
            'payment_id',
            'payment_reference',
            'category',
            'customer_phone',
            'amount',
            'payment_created_at',
            'created_at',
        ]
        read_only_fields = fields


class SettlementBatchSerializer(serializers.ModelSerializer):
    merchant_id = serializers.CharField(source='merchant.merchant_id', read_only=True)
    merchant_name = serializers.CharField(source='merchant.business_name', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)
    transactions = SettlementTransactionSerializer(many=True, read_only=True)

    class Meta:
        model = SettlementBatch
        fields = [
            'id',
            'batch_reference',
            'merchant_id',
            'merchant_name',
            'total_amount',
            'transaction_count',
            'status',
            'notes',
            'created_by_username',
            'created_at',
            'transactions',
        ]
        read_only_fields = fields
