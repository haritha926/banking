from django.contrib import admin

from .models import LedgerEntry


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ('get_source_ref', 'entry_type', 'account_type', 'account_reference', 'amount', 'created_at')
    list_filter = ('entry_type', 'account_type')
    search_fields = ('payment__reference', 'recharge__reference', 'account_reference')

    def get_source_ref(self, obj):
        return obj.payment.reference if obj.payment_id else obj.recharge.reference
    get_source_ref.short_description = 'Reference'
