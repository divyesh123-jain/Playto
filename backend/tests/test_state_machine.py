import uuid

from django.test import TestCase

from ledger.models import Payment
from merchants.models import BankAccount, Merchant
from payouts.models import IdempotencyRecord, Payout
from payouts.state_machine import InvalidTransition, transition


class PayoutStateMachineTests(TestCase):
    def setUp(self):
        self.merchant = Merchant.objects.create(
            name="SM Merchant",
            email="sm@example.com",
        )
        self.bank = BankAccount.objects.create(
            merchant=self.merchant,
            account_holder_name="SM Merchant",
            bank_name="HDFC",
            account_number="111",
            ifsc_code="HDFC0001",
        )
        Payment.objects.create(
            merchant=self.merchant,
            amount_paise=10000,
            description="seed",
        )

    def _make_payout(self, status):
        idem = IdempotencyRecord.objects.create(
            merchant=self.merchant,
            key=uuid.uuid4(),
            expires_at=IdempotencyRecord.make_expires_at(),
        )
        return Payout.objects.create(
            merchant=self.merchant,
            bank_account=self.bank,
            idempotency_record=idem,
            amount_paise=1000,
            status=status,
        )

    def test_failed_to_completed_blocked(self):
        payout = self._make_payout(Payout.STATUS_FAILED)
        with self.assertRaises(InvalidTransition):
            transition(payout, Payout.STATUS_COMPLETED)

    def test_completed_to_pending_blocked(self):
        payout = self._make_payout(Payout.STATUS_COMPLETED)
        with self.assertRaises(InvalidTransition):
            transition(payout, Payout.STATUS_PENDING)

    def test_pending_to_completed_blocked(self):
        payout = self._make_payout(Payout.STATUS_PENDING)
        with self.assertRaises(InvalidTransition):
            transition(payout, Payout.STATUS_COMPLETED)

    def test_processing_to_pending_allowed_for_retry(self):
        payout = self._make_payout(Payout.STATUS_PENDING)
        transition(payout, Payout.STATUS_PROCESSING)
        transition(payout, Payout.STATUS_PENDING)
        payout.refresh_from_db()
        self.assertEqual(payout.status, Payout.STATUS_PENDING)
