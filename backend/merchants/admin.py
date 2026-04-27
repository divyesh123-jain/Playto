from django.contrib import admin
from merchants.models import BankAccount, Merchant


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "email", "created_at")
    search_fields = ("name", "email")


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("id", "merchant", "bank_name", "account_number", "is_active")
    list_filter = ("is_active", "bank_name")
    search_fields = ("account_number", "ifsc_code", "account_holder_name")
