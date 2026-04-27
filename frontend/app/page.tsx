"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import BalanceCard from "@/components/BalanceCard";
import PayoutForm from "@/components/PayoutForm";
import PayoutHistory from "@/components/PayoutHistory";
import TransactionTable from "@/components/TransactionTable";
import { usePolling } from "@/hooks/usePolling";
import {
  getBalance,
  getBankAccounts,
  getMerchants,
  getPayouts,
  getTransactions,
} from "@/lib/api";
import type { Balance, BankAccount, Merchant, Payout, Transaction } from "@/lib/types";

export default function Home() {
  const [merchants, setMerchants] = useState<Merchant[]>([]);
  const [selectedMerchantId, setSelectedMerchantId] = useState<number | null>(null);
  const [balance, setBalance] = useState<Balance | null>(null);
  const [bankAccounts, setBankAccounts] = useState<BankAccount[]>([]);
  const [payouts, setPayouts] = useState<Payout[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const inFlightRef = useRef(false);

  useEffect(() => {
    async function bootstrap() {
      try {
        const merchantList = await getMerchants();
        setMerchants(merchantList);
        if (merchantList.length > 0) {
          setSelectedMerchantId(merchantList[0].id);
        }
      } catch {
        setError("Could not load merchants.");
      } finally {
        setLoading(false);
      }
    }
    void bootstrap();
  }, []);

  const fetchMerchantData = useCallback(async () => {
    if (!selectedMerchantId) {
      return;
    }
    if (inFlightRef.current) {
      return;
    }
    try {
      inFlightRef.current = true;
      setRefreshing(true);
      const [balanceData, banks, payoutData, transactionData] = await Promise.all([
        getBalance(selectedMerchantId),
        getBankAccounts(selectedMerchantId),
        getPayouts(selectedMerchantId),
        getTransactions(selectedMerchantId),
      ]);
      setBalance(balanceData);
      setBankAccounts(banks);
      setPayouts(payoutData);
      setTransactions(transactionData);
      setError("");
    } catch {
      setError("Could not fetch merchant data.");
    } finally {
      inFlightRef.current = false;
      setRefreshing(false);
    }
  }, [selectedMerchantId]);

  usePolling(fetchMerchantData, 5000);

  const selectedMerchant = useMemo(
    () => merchants.find((merchant) => merchant.id === selectedMerchantId) ?? null,
    [merchants, selectedMerchantId],
  );

  return (
    <div className="min-h-screen bg-neutral-50">
      <header className="sticky top-0 z-10 border-b border-neutral-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-neutral-900 text-xs font-semibold text-white">
              P
            </div>
            <div>
              <h1 className="text-sm font-semibold text-neutral-900">Playto Pay</h1>
              <p className="text-xs text-neutral-500">Merchant payout console</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1.5 text-xs text-neutral-500">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  refreshing ? "animate-pulse bg-emerald-500" : "bg-emerald-500"
                }`}
              />
              {refreshing ? "Syncing" : "Live"}
            </span>
            <select
              id="merchant"
              value={selectedMerchantId ?? ""}
              onChange={(event) => setSelectedMerchantId(Number(event.target.value))}
              className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-sm text-neutral-900 outline-none transition focus:border-neutral-900 focus:ring-1 focus:ring-neutral-900"
              disabled={loading || merchants.length === 0}
            >
              {merchants.map((merchant) => (
                <option key={merchant.id} value={merchant.id}>
                  {merchant.name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        <div className="flex items-baseline justify-between">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight text-neutral-900">
              {selectedMerchant?.name ?? "—"}
            </h2>
            <p className="mt-1 text-sm text-neutral-500">
              {selectedMerchant?.email ?? "Loading merchant…"}
            </p>
          </div>
          <p className="text-xs text-neutral-500">Updates every 5s</p>
        </div>

        {error ? (
          <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        ) : null}

        <BalanceCard balance={balance} loading={loading} />

        <div className="grid gap-6 lg:grid-cols-5">
          <div className="lg:col-span-2">
            <PayoutForm
              key={selectedMerchantId ?? "merchant-form"}
              merchantId={selectedMerchantId ?? 0}
              bankAccounts={bankAccounts}
              maxAmountPaise={balance?.available_paise ?? 0}
              onSuccess={fetchMerchantData}
            />
          </div>
          <div className="lg:col-span-3">
            <PayoutHistory payouts={payouts} loading={loading} />
          </div>
        </div>

        <TransactionTable transactions={transactions} loading={loading} />

        <footer className="pt-4 text-center text-xs text-neutral-400">
          Built for the Playto founding engineer challenge
        </footer>
      </main>
    </div>
  );
}
