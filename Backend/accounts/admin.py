from django.contrib import admin

from .models import Merchant, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'phone', 'created_at')
    list_filter = ('role',)
    search_fields = ('user__username', 'phone')


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ('merchant_id', 'business_name', 'user', 'payable_balance', 'created_at')
    search_fields = ('merchant_id', 'business_name', 'user__username')
