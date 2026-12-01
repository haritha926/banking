from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('reference', 'customer', 'merchant', 'category', 'amount', 'status', 'created_at')
    list_filter = ('status', 'category')
    search_fields = ('reference', 'customer__username', 'merchant__merchant_id')
