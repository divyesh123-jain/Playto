import uuid

from django.test import TestCase
from rest_framework.test import APIClient

from ledger.models import Payment
from merchants.models import BankAccount, Merchant
from payouts.models import Payout


class PayoutIdempotencyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.merchant = Merchant.objects.create(
            name="Idempotent Merchant",
            email="idempotent@example.com",
        )
        self.bank_account = BankAccount.objects.create(
            merchant=self.merchant,
            account_holder_name="Idempotent Merchant",
            bank_name="ICICI Bank",
            account_number="0987654321",
            ifsc_code="ICIC0001234",
            is_active=True,
        )
        Payment.objects.create(
            merchant=self.merchant,
            amount_paise=50000,
            description="Initial credit",
            reference="credit-idem",
        )
        self.key = str(uuid.uuid4())

    def _post_payout(self):
        return self.client.post(
            "/api/v1/payouts/",
            data={
                "amount_paise": 10000,
                "bank_account_id": self.bank_account.id,
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.key,
            HTTP_X_MERCHANT_ID=str(self.merchant.id),
        )

    def test_duplicate_request_creates_only_one_payout(self):
        first = self._post_payout()
        second = self._post_payout()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(Payout.objects.filter(merchant=self.merchant).count(), 1)
        self.assertEqual(first.data["id"], second.data["id"])
