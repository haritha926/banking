from django.contrib import admin

from .models import ReconciliationRecord, SettlementBatch, SettlementTransaction


@admin.register(SettlementBatch)
class SettlementBatchAdmin(admin.ModelAdmin):
    list_display = ('batch_reference', 'merchant', 'total_amount', 'transaction_count', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('batch_reference', 'merchant__merchant_id')


@admin.register(SettlementTransaction)
class SettlementTransactionAdmin(admin.ModelAdmin):
    list_display = ('batch', 'payment', 'amount', 'created_at')
    search_fields = ('batch__batch_reference', 'payment__reference')


@admin.register(ReconciliationRecord)
class ReconciliationRecordAdmin(admin.ModelAdmin):
    list_display = ('reference', 'status', 'ledger_status', 'settlement_status', 'performed_by', 'created_at')
    list_filter = ('status', 'ledger_status')
