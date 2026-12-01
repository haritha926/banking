from django.contrib import admin

from .models import LedgerEntry


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ('payment', 'entry_type', 'account_type', 'account_reference', 'amount', 'created_at')
    list_filter = ('entry_type', 'account_type')
    search_fields = ('payment__reference', 'account_reference')
