import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CreditCard,
  ReceiptText,
  Send,
  ShieldCheck,
  Timer,
} from 'lucide-react';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';
import {
  formatCountdown,
  formatINR,
  getScoreTextClass,
} from '@/src/utils/formatters';

export function AccountOverviewPage() {
  const { user, balance, held, transactions, pendingAlertCount, timeoutCountdownSec } =
    useBank();

  const pendingTxn = transactions.find((t) => t.status === 'Under Review');
  const recentTxns = transactions.slice(0, 5);
  const approvedCount = transactions.filter((t) => t.status === 'Approved').length;
  const rejectedCount = transactions.filter((t) => t.status === 'Rejected').length;

  return (
    <CustomerLayout title="Account Overview" maxWidthClass="max-w-7xl">
      {/* KPI Summary Row */}
      <section
        aria-label="Account Summary"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      >
        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Available Balance
          </h2>
          <p className="font-display text-display-md text-light-on-surface tabular-nums mt-1">
            {balance === null ? '—' : formatINR(Math.max(0, balance - held))}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            {user?.accountLabel} · Held {formatINR(held)}
          </p>
        </article>

        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Pending Verification
          </h2>
          <p className="font-display text-display-md text-light-warning tabular-nums mt-1">
            {pendingAlertCount}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Awaiting your decision
          </p>
        </article>

        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Approved Transfers
          </h2>
          <p className="font-display text-display-md text-light-success tabular-nums mt-1">
            {approvedCount}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Approved in recent ledger records
          </p>
        </article>

        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Blocked Attempts
          </h2>
          <p className="font-display text-display-md text-light-error tabular-nums mt-1">
            {rejectedCount}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Rejected in recent ledger records
          </p>
        </article>
      </section>

      {/* Action Required Banner */}
      {pendingTxn && pendingAlertCount > 0 && (
        <section
          aria-label="Pending Verification Notice"
          className="bg-light-surface-container-lowest border border-light-warning rounded-md p-4 lg:p-5 flex flex-col md:flex-row md:items-center justify-between gap-4"
        >
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-title text-title-md text-light-on-surface">
                Action Required: {formatINR(pendingTxn.amount)} to{' '}
                {pendingTxn.counterparty}
              </h2>
              <StatusBadge status="Under Review" />
            </div>
            <p className="font-body text-body-sm text-light-on-surface-variant flex flex-wrap items-center gap-2 tabular-nums">
              <span className="font-mono text-mono-sm">{pendingTxn.id}</span>
              <span aria-hidden="true">·</span>
              <span>XGBoost Score {pendingTxn.mlScore?.toFixed(2) ?? "—"}</span>
              <span aria-hidden="true">·</span>
              <span className="inline-flex items-center gap-1 text-light-warning font-medium">
                <Timer className="w-3.5 h-3.5" aria-hidden="true" />
                Auto-reject in {formatCountdown(timeoutCountdownSec)}
              </span>
            </p>
          </div>
          <Link
            to="/customer/verification"
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded bg-light-primary text-light-on-primary font-label text-label-lg hover:opacity-95 whitespace-nowrap shrink-0"
          >
            <span>Review Transfer</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </section>
      )}

      {/* Quick Actions */}
      <section aria-label="Quick Banking Actions" className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Link
          to="/customer/upi-transfer"
          className="bg-light-surface-container-lowest border border-light-outline-variant hover:border-light-primary rounded-md p-5 flex items-start justify-between gap-4 transition-colors"
        >
          <div className="flex flex-col gap-1">
            <span className="font-title text-title-md text-light-on-surface">
              UPI Money Transfer
            </span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Submit INR transfers for live fraud screening.
            </span>
          </div>
          <Send className="w-5 h-5 text-light-primary shrink-0 mt-0.5" aria-hidden="true" />
        </Link>

        <Link
          to="/customer/atm-simulator"
          className="bg-light-surface-container-lowest border border-light-outline-variant hover:border-light-primary rounded-md p-5 flex items-start justify-between gap-4 transition-colors"
        >
          <div className="flex flex-col gap-1">
            <span className="font-title text-title-md text-light-on-surface">
              ATM Simulator
            </span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Request a simulated ATM withdrawal.
            </span>
          </div>
          <CreditCard className="w-5 h-5 text-light-primary shrink-0 mt-0.5" aria-hidden="true" />
        </Link>

        <Link
          to="/customer/verification"
          className="bg-light-surface-container-lowest border border-light-outline-variant hover:border-light-primary rounded-md p-5 flex items-start justify-between gap-4 transition-colors"
        >
          <div className="flex flex-col gap-1">
            <span className="font-title text-title-md text-light-on-surface">
              Verification Queue
            </span>
            <span className="font-body text-body-sm text-light-on-surface-variant">
              Approve or reject flagged transactions before their deadline.
            </span>
          </div>
          <ShieldCheck className="w-5 h-5 text-light-primary shrink-0 mt-0.5" aria-hidden="true" />
        </Link>
      </section>

      {/* Recent Transactions Table */}
      <section
        aria-label="Recent Transactions"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md overflow-hidden"
      >
        <div className="px-4 lg:px-6 py-4 border-b border-light-outline-variant flex items-center justify-between gap-4">
          <div className="flex items-center gap-2 min-w-0">
            <ReceiptText className="w-4 h-4 text-light-on-surface-variant shrink-0" aria-hidden="true" />
            <h2 className="font-headline text-headline-md text-light-on-surface truncate">
              Recent Activity
            </h2>
          </div>
          <Link
            to="/customer/history"
            className="font-label text-label-sm text-light-primary hover:underline whitespace-nowrap shrink-0"
          >
            View All Transactions
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant bg-light-surface-container-low">
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Txn ID
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Counterparty / Terminal
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Channel
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  ML Score
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase text-right whitespace-nowrap">
                  Amount
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Status
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase text-right whitespace-nowrap">
                  Receipt
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant">
              {recentTxns.length === 0 && <tr><td colSpan={7} className="p-6 text-center text-light-on-surface-variant">No transactions yet.</td></tr>}
              {recentTxns.map((txn) => (
                <tr key={txn.id} className="hover:bg-light-surface-container-low">
                  <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface whitespace-nowrap">
                    {txn.id}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <div className="font-body text-body-sm font-medium text-light-on-surface">
                      {txn.counterparty}
                    </div>
                    <div className="font-mono text-mono-sm text-light-on-surface-variant">
                      {txn.identifier}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-body text-body-sm text-light-on-surface-variant whitespace-nowrap">
                    {txn.channel}
                  </td>
                  <td
                    className={`px-4 py-3 font-mono text-mono-sm font-medium tabular-nums whitespace-nowrap ${getScoreTextClass(
                      txn.mlScore
                    )}`}
                  >
                    {txn.mlScore?.toFixed(2) ?? "—"}
                  </td>
                  <td className="px-4 py-3 font-body text-body-sm font-medium text-light-on-surface text-right tabular-nums whitespace-nowrap">
                    {txn.direction === "incoming" ? "+" : "−"}{formatINR(txn.amount)}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <StatusBadge status={txn.status} showIcon={false} />
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    <Link
                      to={`/customer/transactions/${txn.id}`}
                      className="font-label text-label-sm text-light-primary hover:underline"
                    >
                      {txn.status === 'Approved' ? 'Receipt' : 'View'}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </CustomerLayout>
  );
}
