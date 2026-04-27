from rest_framework import serializers

from merchants.models import BankAccount
from payouts.models import Payout


class PayoutCreateSerializer(serializers.Serializer):
    amount_paise = serializers.IntegerField(min_value=1)
    bank_account_id = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        merchant = self.context["merchant"]
        bank_account_id = attrs["bank_account_id"]
        try:
            bank_account = BankAccount.objects.get(
                id=bank_account_id,
                merchant=merchant,
                is_active=True,
            )
        except BankAccount.DoesNotExist as exc:
            raise serializers.ValidationError(
                {"bank_account_id": "Invalid or inactive bank account for merchant."}
            ) from exc

        attrs["bank_account"] = bank_account
        return attrs


class PayoutSerializer(serializers.ModelSerializer):
    bank_account_id = serializers.IntegerField(source="bank_account.id", read_only=True)
    idempotency_key = serializers.UUIDField(source="idempotency_record.key", read_only=True)

    class Meta:
        model = Payout
        fields = (
            "id",
            "merchant",
            "bank_account_id",
            "idempotency_key",
            "amount_paise",
            "status",
            "attempts",
            "failure_reason",
            "created_at",
            "updated_at",
        )
