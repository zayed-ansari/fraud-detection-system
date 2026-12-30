import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';
import { formatINR } from '@/src/utils/formatters';

export function TransactionHistoryPage() {
  const { transactions } = useBank();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [channelFilter, setChannelFilter] = useState('all');

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return transactions.filter((txn) => {
      const matchSearch =
        !q ||
        txn.id.toLowerCase().includes(q) ||
        txn.counterparty.toLowerCase().includes(q) ||
        txn.identifier.toLowerCase().includes(q) ||
        txn.channel.toLowerCase().includes(q);
      const matchStatus = statusFilter === 'all' || txn.status === statusFilter;
      const matchChannel =
        channelFilter === 'all' || txn.channelCategory === channelFilter;
      return matchSearch && matchStatus && matchChannel;
    });
  }, [transactions, search, statusFilter, channelFilter]);

  return (
    <CustomerLayout
      title="Transaction History"
      showShield={false}
      maxWidthClass="max-w-7xl"
    >
      {/* Search & Filter Bar */}
      <section
        aria-label="Search and Filters"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-4 flex flex-col md:flex-row md:items-center justify-between gap-3"
      >
        <div className="flex-1 max-w-md relative">
          <Search
            className="w-4 h-4 text-light-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by Txn ID, payee, or VPA..."
            className="w-full pl-9 pr-3 py-2 rounded border border-light-outline-variant bg-light-surface-container-lowest font-body text-body-sm text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter by status"
            className="rounded border border-light-outline-variant bg-light-surface-container-lowest px-3 py-2 font-body text-body-sm text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          >
            <option value="all">All Statuses</option>
            <option value="Awaiting Screening">Awaiting Screening</option>
            <option value="Under Review">Under Review</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
          </select>
          <select
            value={channelFilter}
            onChange={(e) => setChannelFilter(e.target.value)}
            aria-label="Filter by channel"
            className="rounded border border-light-outline-variant bg-light-surface-container-lowest px-3 py-2 font-body text-body-sm text-light-on-surface focus:border-light-primary focus:ring-1 focus:ring-light-primary"
          >
            <option value="all">All Channels</option>
            <option value="UPI">UPI</option>
            <option value="ATM">ATM</option>
          </select>
        </div>
      </section>

      {/* High-Readability Transaction Table */}
      <section
        aria-label="Transaction Ledger"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md overflow-hidden"
      >
        <div className="w-full overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-outline-variant bg-light-surface-container-low">
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap"
                >
                  Txn ID
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap"
                >
                  Counterparty / Terminal
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap"
                >
                  Channel
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap"
                >
                  Timestamp
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase text-right whitespace-nowrap"
                >
                  Amount
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase whitespace-nowrap"
                >
                  Status
                </th>
                <th
                  scope="col"
                  className="px-4 py-3 font-label text-label-sm text-light-on-surface-variant uppercase text-right whitespace-nowrap"
                >
                  Receipt
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-outline-variant">
              {filtered.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-4 py-10 text-center font-body text-body-sm text-light-on-surface-variant"
                  >
                    No transactions match the selected filters.{' '}
                    <button
                      type="button"
                      onClick={() => {
                        setSearch('');
                        setStatusFilter('all');
                        setChannelFilter('all');
                      }}
                      className="text-light-primary font-medium hover:underline ml-1"
                    >
                      Clear filters
                    </button>
                  </td>
                </tr>
              ) : (
                filtered.map((txn) => (
                  <tr
                    key={txn.id}
                    className="hover:bg-light-surface-container-low"
                  >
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
                    <td className="px-4 py-3 font-mono text-mono-sm text-light-on-surface-variant tabular-nums whitespace-nowrap">
                      {txn.timestamp}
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
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </CustomerLayout>
  );
}
