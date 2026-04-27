import { formatPaise } from "@/lib/currency";
import type { Payout } from "@/lib/types";

type PayoutHistoryProps = {
  payouts: Payout[];
  loading: boolean;
};

const statusDot: Record<Payout["status"], string> = {
  pending: "bg-neutral-400",
  processing: "bg-blue-500",
  completed: "bg-emerald-500",
  failed: "bg-red-500",
};

function StatusPill({ status }: { status: Payout["status"] }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-neutral-200 bg-white px-2 py-0.5 text-xs font-medium text-neutral-700">
      <span className={`h-1.5 w-1.5 rounded-full ${statusDot[status]}`} />
      {status}
    </span>
  );
}

export default function PayoutHistory({ payouts, loading }: PayoutHistoryProps) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-white">
      <div className="flex items-baseline justify-between border-b border-neutral-200 px-6 py-4">
        <h2 className="text-base font-semibold text-neutral-900">Payouts</h2>
        <span className="text-xs text-neutral-500">{payouts.length} total</span>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase tracking-wider text-neutral-500">
              <th className="px-6 py-3 font-medium">ID</th>
              <th className="px-6 py-3 font-medium">Amount</th>
              <th className="px-6 py-3 font-medium">Status</th>
              <th className="px-6 py-3 font-medium">Attempts</th>
              <th className="px-6 py-3 font-medium">Created</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td className="px-6 py-6 text-neutral-500" colSpan={5}>
                  Loading…
                </td>
              </tr>
            ) : payouts.length === 0 ? (
              <tr>
                <td className="px-6 py-6 text-neutral-500" colSpan={5}>
                  No payouts yet.
                </td>
              </tr>
            ) : (
              payouts.map((payout) => (
                <tr
                  key={payout.id}
                  className="border-t border-neutral-100 transition hover:bg-neutral-50"
                >
                  <td className="px-6 py-3 font-mono text-xs text-neutral-500">
                    #{payout.id}
                  </td>
                  <td className="px-6 py-3 font-medium text-neutral-900 tabular-nums">
                    {formatPaise(payout.amount_paise)}
                  </td>
                  <td className="px-6 py-3">
                    <StatusPill status={payout.status} />
                  </td>
                  <td className="px-6 py-3 text-neutral-700 tabular-nums">
                    {payout.attempts}
                  </td>
                  <td className="px-6 py-3 text-neutral-500 tabular-nums">
                    {new Date(payout.created_at).toLocaleString("en-IN", {
                      day: "2-digit",
                      month: "short",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
