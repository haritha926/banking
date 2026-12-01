from rest_framework import serializers

from .models import Wallet


class WalletSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    phone = serializers.CharField(source='user.profile.phone', read_only=True)

    class Meta:
        model = Wallet
        fields = ['id', 'username', 'phone', 'balance', 'currency', 'created_at', 'updated_at']
        read_only_fields = fields
