export type Merchant = {
  id: number;
  name: string;
  email: string;
};

export type Balance = {
  available_paise: number;
  held_paise: number;
  total_paise: number;
};

export type BankAccount = {
  id: number;
  account_holder_name: string;
  bank_name: string;
  account_number: string;
  ifsc_code: string;
  is_active: boolean;
};

export type Payout = {
  id: number;
  merchant: number;
  bank_account_id: number;
  idempotency_key: string;
  amount_paise: number;
  status: "pending" | "processing" | "completed" | "failed";
  attempts: number;
  failure_reason: string;
  created_at: string;
  updated_at: string;
};

export type Transaction = {
  id: number;
  type: "credit" | "debit";
  amount_paise: number;
  description: string;
  reference: string;
  created_at: string;
};
