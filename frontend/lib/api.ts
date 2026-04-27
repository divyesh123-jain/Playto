import axios from "axios";
import type { Balance, BankAccount, Merchant, Payout, Transaction } from "@/lib/types";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000",
  headers: {
    "Content-Type": "application/json",
  },
});

export async function getMerchants(): Promise<Merchant[]> {
  const { data } = await api.get<Merchant[]>("/api/v1/merchants/");
  return data;
}

export async function getBalance(merchantId: number): Promise<Balance> {
  const { data } = await api.get<Balance>(`/api/v1/merchants/${merchantId}/balance/`);
  return data;
}

export async function getBankAccounts(merchantId: number): Promise<BankAccount[]> {
  const { data } = await api.get<BankAccount[]>(
    `/api/v1/merchants/${merchantId}/bank-accounts/`,
  );
  return data;
}

export async function getPayouts(merchantId: number): Promise<Payout[]> {
  const { data } = await api.get<Payout[]>(`/api/v1/payouts/?merchant_id=${merchantId}`);
  return data;
}

export async function getTransactions(merchantId: number): Promise<Transaction[]> {
  const { data } = await api.get<Transaction[]>(
    `/api/v1/transactions/?merchant_id=${merchantId}`,
  );
  return data;
}

export async function createPayout(
  merchantId: number,
  payload: { amount_paise: number; bank_account_id: number },
  idempotencyKey: string,
): Promise<Payout> {
  const { data } = await api.post<Payout>("/api/v1/payouts/", payload, {
    headers: {
      "X-Merchant-ID": String(merchantId),
      "Idempotency-Key": idempotencyKey,
    },
  });
  return data;
}
