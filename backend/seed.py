from ledger.models import Payment
from merchants.models import BankAccount, Merchant
from payouts.models import IdempotencyRecord, Payout


def create_merchant(name, email, bank_number, ifsc):
    merchant, _ = Merchant.objects.get_or_create(name=name, email=email)
    bank_account, _ = BankAccount.objects.get_or_create(
        merchant=merchant,
        account_number=bank_number,
        defaults={
            "account_holder_name": name,
            "bank_name": "HDFC Bank",
            "ifsc_code": ifsc,
            "is_active": True,
        },
    )
    return merchant, bank_account


rahul, rahul_bank = create_merchant(
    "Rahul Design Agency",
    "rahul@agency.example",
    "501001001001",
    "HDFC0001001",
)
priya, priya_bank = create_merchant(
    "Priya Content Studio",
    "priya@studio.example",
    "501001001002",
    "HDFC0001002",
)
karan, karan_bank = create_merchant(
    "Karan Dev Shop",
    "karan@devshop.example",
    "501001001003",
    "HDFC0001003",
)

for merchant, amounts in (
    (rahul, [980000, 925000, 1000000]),
    (priya, [780000, 800000]),
    (karan, [1000000, 950000, 900000, 930000]),
):
    for amount in amounts:
        Payment.objects.get_or_create(
            merchant=merchant,
            amount_paise=amount,
            description="Customer payment",
            reference=f"{merchant.id}-{amount}",
        )

for merchant, bank, amount, status, key in (
    (rahul, rahul_bank, 300000, Payout.STATUS_COMPLETED, "00000000-0000-0000-0000-000000000001"),
    (rahul, rahul_bank, 150000, Payout.STATUS_FAILED, "00000000-0000-0000-0000-000000000002"),
    (rahul, rahul_bank, 125000, Payout.STATUS_PENDING, "00000000-0000-0000-0000-000000000003"),
    (priya, priya_bank, 200000, Payout.STATUS_COMPLETED, "00000000-0000-0000-0000-000000000004"),
    (priya, priya_bank, 90000, Payout.STATUS_PENDING, "00000000-0000-0000-0000-000000000005"),
    (karan, karan_bank, 150000, Payout.STATUS_COMPLETED, "00000000-0000-0000-0000-000000000006"),
    (karan, karan_bank, 140000, Payout.STATUS_COMPLETED, "00000000-0000-0000-0000-000000000007"),
    (karan, karan_bank, 130000, Payout.STATUS_COMPLETED, "00000000-0000-0000-0000-000000000008"),
):
    idem, _ = IdempotencyRecord.objects.get_or_create(
        merchant=merchant,
        key=key,
        defaults={
            "response_body": {},
            "response_status_code": 201,
            "expires_at": IdempotencyRecord.make_expires_at(),
        },
    )
    Payout.objects.get_or_create(
        merchant=merchant,
        bank_account=bank,
        idempotency_record=idem,
        amount_paise=amount,
        defaults={
            "status": status,
            "attempts": 1 if status in (Payout.STATUS_COMPLETED, Payout.STATUS_FAILED) else 0,
        },
    )

print("Seeded merchants, payments, and payouts.")
