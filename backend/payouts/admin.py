from django.contrib import admin
from payouts.models import IdempotencyRecord, Payout


@admin.register(IdempotencyRecord)
class IdempotencyRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "merchant", "key", "response_status_code", "expires_at")
    list_filter = ("expires_at",)
    search_fields = ("key",)


@admin.register(Payout)
class PayoutAdmin(admin.ModelAdmin):
    list_display = ("id", "merchant", "amount_paise", "status", "attempts", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("failure_reason",)
