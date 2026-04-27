"use client";

import { useMemo, useState } from "react";
import { v4 as uuidv4 } from "uuid";

import { createPayout } from "@/lib/api";
import { formatPaise } from "@/lib/currency";
import type { BankAccount } from "@/lib/types";

type PayoutFormProps = {
  merchantId: number;
  bankAccounts: BankAccount[];
  maxAmountPaise: number;
  onSuccess: () => Promise<void> | void;
};

export default function PayoutForm({
  merchantId,
  bankAccounts,
  maxAmountPaise,
  onSuccess,
}: PayoutFormProps) {
  const [amountRupees, setAmountRupees] = useState<string>("");
  const [bankAccountId, setBankAccountId] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>("");
  const [success, setSuccess] = useState<string>("");

  const parsedAmountPaise = useMemo(() => {
    const amount = Number(amountRupees);
    if (!Number.isFinite(amount) || amount <= 0) {
      return 0;
    }
    return Math.round(amount * 100);
  }, [amountRupees]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    if (!parsedAmountPaise || !bankAccountId) {
      setError("Enter a valid amount and bank account.");
      return;
    }
    if (parsedAmountPaise > maxAmountPaise) {
      setError("Requested amount exceeds available balance.");
      return;
    }

    try {
      setLoading(true);
      await createPayout(
        merchantId,
        {
          amount_paise: parsedAmountPaise,
          bank_account_id: Number(bankAccountId),
        },
        uuidv4(),
      );
      setAmountRupees("");
      setSuccess("Payout requested.");
      await onSuccess();
    } catch {
      setError("Payout request failed. Try again.");
    } finally {
      setLoading(false);
    }
  }

  const inputClass =
    "w-full rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 placeholder:text-neutral-400 outline-none transition focus:border-neutral-900 focus:ring-1 focus:ring-neutral-900";

  return (
    <section className="rounded-lg border border-neutral-200 bg-white p-6">
      <div className="flex items-baseline justify-between">
        <h2 className="text-base font-semibold text-neutral-900">Request Payout</h2>
        <span className="text-xs text-neutral-500 tabular-nums">
          Max {formatPaise(maxAmountPaise)}
        </span>
      </div>
      <form className="mt-5 space-y-4" onSubmit={handleSubmit}>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-neutral-700" htmlFor="amount">
            Amount (INR)
          </label>
          <input
            id="amount"
            type="number"
            min="1"
            step="0.01"
            value={amountRupees}
            onChange={(event) => setAmountRupees(event.target.value)}
            className={`${inputClass} tabular-nums`}
            placeholder="5000.00"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-medium text-neutral-700" htmlFor="bank">
            Bank Account
          </label>
          <select
            id="bank"
            value={bankAccountId}
            onChange={(event) => setBankAccountId(event.target.value)}
            className={inputClass}
          >
            <option value="">Select account</option>
            {bankAccounts.map((account) => (
              <option key={account.id} value={account.id}>
                {account.bank_name} · ••••{account.account_number.slice(-4)}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-center justify-between pt-1">
          <div className="min-h-[1rem] text-xs">
            {error ? <span className="text-red-600">{error}</span> : null}
            {success ? <span className="text-emerald-600">{success}</span> : null}
          </div>
          <button
            type="submit"
            disabled={loading}
            className="rounded-md bg-neutral-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-neutral-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Submitting…" : "Create payout"}
          </button>
        </div>
      </form>
    </section>
  );
}
