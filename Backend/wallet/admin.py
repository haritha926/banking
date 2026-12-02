from django.contrib import admin

from .models import Wallet, WalletRecharge


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'currency', 'updated_at')
    search_fields = ('user__username',)


@admin.register(WalletRecharge)
class WalletRechargeAdmin(admin.ModelAdmin):
    list_display = ('reference', 'user', 'amount', 'currency', 'gateway', 'status', 'created_at')
    list_filter = ('status', 'gateway')
    search_fields = ('reference', 'gateway_order_id', 'gateway_payment_id', 'user__username')
