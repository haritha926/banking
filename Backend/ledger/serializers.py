from rest_framework import serializers

from .models import LedgerEntry


class LedgerEntrySerializer(serializers.ModelSerializer):
    payment_reference = serializers.SerializerMethodField()
    source_type = serializers.SerializerMethodField()
    payment_category = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    class Meta:
        model = LedgerEntry
        fields = [
            'id',
            'source_type',
            'payment_reference',
            'payment_category',
            'payment_status',
            'account_type',
            'account_reference',
            'entry_type',
            'amount',
            'description',
            'created_at',
        ]
        read_only_fields = fields

    def get_source_type(self, obj):
        return 'PAYMENT' if obj.payment_id else 'RECHARGE'

    def get_payment_reference(self, obj):
        if obj.payment_id:
            return obj.payment.reference
        if obj.recharge_id:
            return obj.recharge.reference
        return '—'

    def get_payment_category(self, obj):
        if obj.payment_id:
            return obj.payment.category
        return 'RECHARGE'

    def get_payment_status(self, obj):
        if obj.payment_id:
            return obj.payment.status
        if obj.recharge_id:
            return obj.recharge.status
        return '—'
