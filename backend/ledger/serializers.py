from rest_framework import serializers

from ledger.models import Payment
from payouts.models import Payout


class PaymentSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ("id", "type", "amount_paise", "description", "reference", "created_at")

    def get_type(self, _obj):
        return "credit"


class PayoutLedgerSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    reference = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = ("id", "type", "amount_paise", "description", "reference", "created_at")

    def get_type(self, _obj):
        return "debit"

    def get_description(self, _obj):
        return "Payout completed"

    def get_reference(self, obj):
        return f"PO-{obj.id}"
