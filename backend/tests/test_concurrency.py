import threading
import uuid

from django.db import connection
from django.test import Client, TransactionTestCase

from ledger.models import Payment
from merchants.models import BankAccount, Merchant
from payouts.models import Payout


class PayoutConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.merchant = Merchant.objects.create(
            name="Concurrent Merchant",
            email="concurrent@example.com",
        )
        self.bank_account = BankAccount.objects.create(
            merchant=self.merchant,
            account_holder_name="Concurrent Merchant",
            bank_name="HDFC Bank",
            account_number="1234567890",
            ifsc_code="HDFC0001234",
            is_active=True,
        )
        Payment.objects.create(
            merchant=self.merchant,
            amount_paise=10000,
            description="Initial credit",
            reference="credit-1",
        )

    def _create_payout(self, statuses, idx):
        client = Client()
        response = client.post(
            "/api/v1/payouts/",
            data={
                "amount_paise": 6000,
                "bank_account_id": self.bank_account.id,
            },
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            HTTP_X_MERCHANT_ID=str(self.merchant.id),
        )
        statuses[idx] = response.status_code

    def test_concurrent_payouts_only_one_succeeds(self):
        if connection.vendor == "sqlite":
            self.skipTest("Concurrency locking test requires PostgreSQL row-level locking.")

        statuses = [None, None]
        threads = [
            threading.Thread(target=self._create_payout, args=(statuses, 0)),
            threading.Thread(target=self._create_payout, args=(statuses, 1)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(sorted(statuses), [201, 402])
        self.assertEqual(Payout.objects.filter(merchant=self.merchant).count(), 1)
        self.assertGreaterEqual(self.merchant.get_balance()["available_paise"], 0)
