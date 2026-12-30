import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { AdminLayout } from '@/src/components/layouts/AdminLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';
import { formatINR, getScoreTextClass } from '@/src/utils/formatters';

export function DecisionAuditPage() {
  const { auditLogs, attributionCounts } = useBank();

  const [search, setSearch] = useState('');
  const [makerFilter, setMakerFilter] = useState('all');
  const [outcomeFilter, setOutcomeFilter] = useState('all');

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return auditLogs.filter((entry) => {
      const matchSearch =
        !q ||
        entry.transactionId.toLowerCase().includes(q) ||
        entry.reason.toLowerCase().includes(q) ||
        entry.decidedBy.toLowerCase().includes(q);
      const matchMaker =
        makerFilter === 'all' || entry.decidedBy === makerFilter;
      const matchOutcome =
        outcomeFilter === 'all' || entry.finalStatus === outcomeFilter;
      return matchSearch && matchMaker && matchOutcome;
    });
  }, [auditLogs, search, makerFilter, outcomeFilter]);

  return (
    <AdminLayout title="Decision Audit History">
      {/* Attribution Breakdown Cards */}
      <section
        aria-label="Decision Attribution Breakdown"
        className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      >
        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Automated Screening
          </h2>
          <p className="font-display text-display-md text-light-on-surface tabular-nums mt-1">
            {attributionCounts.automated.toLocaleString('en-IN')}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Automated approvals
          </p>
        </article>
        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Customer User
          </h2>
          <p className="font-display text-display-md text-light-on-surface tabular-nums mt-1">
            {attributionCounts.user.toLocaleString('en-IN')}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Portal approve / reject
          </p>
        </article>
        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Timeout Agent
          </h2>
          <p className="font-display text-display-md text-light-error tabular-nums mt-1">
            {attributionCounts.timeoutAgent.toLocaleString('en-IN')}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Auto-rejected on expiry
          </p>
        </article>
        <article className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4">
          <h2 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            Validation
          </h2>
          <p className="font-display text-display-md text-light-on-surface tabular-nums mt-1">
            {attributionCounts.validation.toLocaleString('en-IN')}
          </p>
          <p className="font-body text-body-sm text-light-on-surface-variant mt-1">
            Ledger validation rejections
          </p>
        </article>
      </section>

      {/* Audit Filters */}
      <section
        aria-label="Audit Log Filters"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4 flex flex-col md:flex-row md:items-center justify-between gap-4"
      >
        <div className="flex flex-col sm:flex-row sm:items-center gap-2 flex-1">
          <div className="relative flex-1 max-w-sm">
            <Search
              className="w-4 h-4 text-light-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2"
              aria-hidden="true"
            />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search TXN ID or reason..."
              className="w-full pl-9 pr-3 py-1.5 rounded border border-light-outline-variant bg-light-surface-container-lowest font-body text-body-sm text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
            />
          </div>
          <select
            value={makerFilter}
            onChange={(e) => setMakerFilter(e.target.value)}
            aria-label="Filter by decision maker"
            className="rounded border border-light-outline-variant bg-light-surface-container-lowest font-body text-body-sm text-light-on-surface px-3 py-1.5"
          >
            <option value="all">All Decision Makers</option>
            <option value="Automated Screening">Automated Screening</option>
            <option value="User">Customer User</option>
            <option value="Timeout Agent">Timeout Agent</option>
            <option value="Validation">Validation</option>
          </select>
          <select
            value={outcomeFilter}
            onChange={(e) => setOutcomeFilter(e.target.value)}
            aria-label="Filter by final status"
            className="rounded border border-light-outline-variant bg-light-surface-container-lowest font-body text-body-sm text-light-on-surface px-3 py-1.5"
          >
            <option value="all">All Outcomes</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
          </select>
        </div>
        <span className="font-body text-body-sm text-light-on-surface-variant whitespace-nowrap">
          Recent ledger decisions
        </span>
      </section>

      {/* Audit Log Table */}
      <section
        aria-label="Decision Audit Log Table"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md overflow-hidden"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant bg-light-surface-container-low">
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Decided At
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Transaction ID
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Channel
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase text-right whitespace-nowrap">
                  Amount
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  XGBoost V2
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Decided By
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Final Status
                </th>
                <th className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap">
                  Reason / Flags
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant">
              {filtered.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-10 text-center font-body text-body-sm text-light-on-surface-variant"
                  >
                    No audit records match the selected filters.
                  </td>
                </tr>
              ) : (
                filtered.map((entry) => (
                  <tr
                    key={entry.id}
                    className="hover:bg-light-surface-container-low"
                  >
                    <td className="px-4 py-3 font-body text-body-sm text-light-on-surface-variant tabular-nums whitespace-nowrap">
                      {entry.decidedAt}
                    </td>
                    <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface whitespace-nowrap">
                      {entry.transactionId}
                    </td>
                    <td className="px-4 py-3 font-body text-body-sm text-light-on-surface whitespace-nowrap">
                      {entry.channel}
                    </td>
                    <td className="px-4 py-3 font-body text-body-sm text-light-on-surface text-right tabular-nums whitespace-nowrap">
                      {formatINR(entry.amount)}
                    </td>
                    <td
                      className={`px-4 py-3 font-mono text-mono-sm tabular-nums whitespace-nowrap ${getScoreTextClass(
                        entry.mlScore
                      )}`}
                    >
                      {entry.mlScore?.toFixed(2) ?? "—"}
                    </td>
                    <td className="px-4 py-3 font-body text-body-sm text-light-on-surface font-medium whitespace-nowrap">
                      {entry.decidedBy}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <StatusBadge status={entry.finalStatus} />
                    </td>
                    <td className="px-4 py-3 font-body text-body-sm text-light-on-surface-variant whitespace-nowrap">
                      {entry.reason}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </AdminLayout>
  );
}
