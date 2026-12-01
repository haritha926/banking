from rest_framework import serializers

from .models import LedgerEntry


class LedgerEntrySerializer(serializers.ModelSerializer):
    payment_reference = serializers.CharField(source='payment.reference', read_only=True)
    payment_category = serializers.CharField(source='payment.category', read_only=True)
    payment_status = serializers.CharField(source='payment.status', read_only=True)

    class Meta:
        model = LedgerEntry
        fields = [
            'id',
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
