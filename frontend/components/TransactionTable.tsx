import { formatPaise } from "@/lib/currency";
import type { Transaction } from "@/lib/types";

type TransactionTableProps = {
  transactions: Transaction[];
  loading: boolean;
};

export default function TransactionTable({
  transactions,
  loading,
}: TransactionTableProps) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-white">
      <div className="flex items-baseline justify-between border-b border-neutral-200 px-6 py-4">
        <h2 className="text-base font-semibold text-neutral-900">Ledger</h2>
        <span className="text-xs text-neutral-500">{transactions.length} entries</span>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase tracking-wider text-neutral-500">
              <th className="px-6 py-3 font-medium">Type</th>
              <th className="px-6 py-3 font-medium">Amount</th>
              <th className="px-6 py-3 font-medium">Description</th>
              <th className="px-6 py-3 font-medium">Reference</th>
              <th className="px-6 py-3 font-medium">Date</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td className="px-6 py-6 text-neutral-500" colSpan={5}>
                  Loading…
                </td>
              </tr>
            ) : transactions.length === 0 ? (
              <tr>
                <td className="px-6 py-6 text-neutral-500" colSpan={5}>
                  No ledger entries yet.
                </td>
              </tr>
            ) : (
              transactions.map((entry) => {
                const isCredit = entry.type === "credit";
                return (
                  <tr
                    key={`${entry.type}-${entry.id}`}
                    className="border-t border-neutral-100 transition hover:bg-neutral-50"
                  >
                    <td className="px-6 py-3">
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-neutral-700">
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            isCredit ? "bg-emerald-500" : "bg-neutral-400"
                          }`}
                        />
                        {entry.type}
                      </span>
                    </td>
                    <td
                      className={`px-6 py-3 font-medium tabular-nums ${
                        isCredit ? "text-emerald-700" : "text-neutral-900"
                      }`}
                    >
                      {isCredit ? "+" : "−"}
                      {formatPaise(entry.amount_paise)}
                    </td>
                    <td className="px-6 py-3 text-neutral-700">{entry.description}</td>
                    <td className="px-6 py-3 font-mono text-xs text-neutral-500">
                      {entry.reference || "—"}
                    </td>
                    <td className="px-6 py-3 text-neutral-500 tabular-nums">
                      {new Date(entry.created_at).toLocaleString("en-IN", {
                        day: "2-digit",
                        month: "short",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
