from django.db import models
from django.db.models import BigIntegerField, Case, Sum, Value, When
from django.db.models.functions import Coalesce


class Merchant(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("id",)

    def __str__(self):
        return f"{self.name} <{self.email}>"

    def get_balance(self):
        from ledger.models import Payment
        from payouts.models import Payout

        total_credits = Payment.objects.filter(merchant=self).aggregate(
            total=Coalesce(Sum("amount_paise"), Value(0), output_field=BigIntegerField())
        )["total"]

        payout_buckets = Payout.objects.filter(merchant=self).aggregate(
            settled=Coalesce(
                Sum(
                    Case(
                        When(status=Payout.STATUS_COMPLETED, then="amount_paise"),
                        default=Value(0),
                        output_field=BigIntegerField(),
                    )
                ),
                Value(0),
                output_field=BigIntegerField(),
            ),
            held=Coalesce(
                Sum(
                    Case(
                        When(
                            status__in=[Payout.STATUS_PENDING, Payout.STATUS_PROCESSING],
                            then="amount_paise",
                        ),
                        default=Value(0),
                        output_field=BigIntegerField(),
                    )
                ),
                Value(0),
                output_field=BigIntegerField(),
            ),
        )
        settled = payout_buckets["settled"]
        held = payout_buckets["held"]
        total = total_credits - settled
        return {
            "available_paise": total - held,
            "held_paise": held,
            "total_paise": total,
        }


class BankAccount(models.Model):
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name="bank_accounts",
    )
    account_holder_name = models.CharField(max_length=200)
    bank_name = models.CharField(max_length=120)
    account_number = models.CharField(max_length=34)
    ifsc_code = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("id",)

    def __str__(self):
        return f"{self.bank_name} ••••{self.account_number[-4:]}"
