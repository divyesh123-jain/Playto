import { formatPaise } from "@/lib/currency";
import type { Balance } from "@/lib/types";

type BalanceCardProps = {
  balance: Balance | null;
  loading: boolean;
};

export default function BalanceCard({ balance, loading }: BalanceCardProps) {
  if (loading || !balance) {
    return (
      <div className="grid gap-px overflow-hidden rounded-lg border border-neutral-200 bg-neutral-200 md:grid-cols-3">
        {[1, 2, 3].map((key) => (
          <div key={key} className="h-32 animate-pulse bg-white" />
        ))}
      </div>
    );
  }

  const items = [
    {
      label: "Available",
      value: balance.available_paise,
      hint: "Ready to withdraw",
      dot: "bg-emerald-500",
    },
    {
      label: "Held",
      value: balance.held_paise,
      hint: "In flight payouts",
      dot: "bg-amber-500",
    },
    {
      label: "Total",
      value: balance.total_paise,
      hint: "Available plus held",
      dot: "bg-neutral-300",
    },
  ];

  return (
    <div className="grid gap-px overflow-hidden rounded-lg border border-neutral-200 bg-neutral-200 md:grid-cols-3">
      {items.map((item) => (
        <div key={item.label} className="bg-white p-6">
          <div className="flex items-center gap-2">
            <span className={`h-1.5 w-1.5 rounded-full ${item.dot}`} aria-hidden />
            <p className="text-xs font-medium uppercase tracking-wider text-neutral-500">
              {item.label}
            </p>
          </div>
          <p className="mt-3 text-2xl font-semibold tracking-tight text-neutral-900 tabular-nums">
            {formatPaise(item.value)}
          </p>
          <p className="mt-1 text-xs text-neutral-500">{item.hint}</p>
        </div>
      ))}
    </div>
  );
}
