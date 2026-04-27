from django.contrib import admin
from ledger.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "merchant", "amount_paise", "description", "created_at")
    list_filter = ("created_at",)
    search_fields = ("description", "reference")
