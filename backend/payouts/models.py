from django.db import models
from django.utils import timezone
from datetime import timedelta

from merchants.models import BankAccount, Merchant


class IdempotencyRecord(models.Model):
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name="idempotency_records",
    )
    key = models.UUIDField()
    response_body = models.JSONField(null=True, blank=True)
    response_status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("merchant", "key"),
                name="uniq_idempotency_per_merchant",
            )
        ]
        ordering = ("-created_at", "-id")

    @staticmethod
    def make_expires_at():
        return timezone.now() + timedelta(hours=24)

    def is_expired(self):
        return timezone.now() >= self.expires_at


class Payout(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = (
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
    )

    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name="payouts",
    )
    bank_account = models.ForeignKey(
        BankAccount,
        on_delete=models.PROTECT,
        related_name="payouts",
    )
    idempotency_record = models.OneToOneField(
        IdempotencyRecord,
        on_delete=models.PROTECT,
        related_name="payout",
    )
    amount_paise = models.BigIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    failure_reason = models.CharField(max_length=255, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self):
        return f"Payout {self.id} {self.status} {self.amount_paise} paise"
