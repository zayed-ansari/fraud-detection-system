import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Download } from 'lucide-react';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';
import { formatINR, getScoreTextClass } from '@/src/utils/formatters';

export function TransactionReceiptPage() {
  const { id } = useParams<{ id: string }>();
  const { transactions } = useBank();
  const [downloaded, setDownloaded] = useState(false);

  const transaction =
    transactions.find((t) => t.id === id);
  if (!transaction) return <CustomerLayout title="Transaction details" backLink={{to:'/customer/history', label:'History'}}><p>Transaction not found in the latest ledger records.</p></CustomerLayout>;

  function handleDownloadReceipt() {
    if (!transaction || transaction.status !== 'Approved') return;
    const lines = [
      'UserBank — Simulated Transaction Receipt',
      '===========================================',
      `Transaction ID:       ${transaction.id}`,
      `Ledger Reference:     ${transaction.id}`,
      `Status:               ${transaction.status}`,
      `Amount:               ${formatINR(transaction.amount)}`,
      `Counterparty:         ${transaction.counterparty} (${transaction.identifier})`,
      `Channel:              ${transaction.channel}`,
      `Source Account:       ${transaction.sourceAccount}`,
      `Timestamp:            ${transaction.timestamp}`,
      '',
      'XGBoost V2 Screening Audit',
      '--------------------------',
      `ML Risk Score:        ${transaction.mlScore?.toFixed(2) ?? "—"}`,
      `Behavioural Flag:     ${transaction.behaviouralFlags.join(', ')}`,
      `Decision Attribution: ${transaction.decisionAttribution}`,
    ];
    const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `UserBank-Receipt-${transaction.id}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    setDownloaded(true);
  }

  return (
    <CustomerLayout
      title={transaction.id}
      backLink={{ to: '/customer/history', label: 'History' }}
      maxWidthClass="max-w-4xl"
      headerAction={transaction.status === "Approved" ? (
        <button
          type="button"
          onClick={handleDownloadReceipt}
          className="inline-flex items-center gap-1.5 px-3 sm:px-4 py-1.5 rounded bg-light-primary text-light-on-primary font-label text-label-sm hover:opacity-95 whitespace-nowrap shrink-0"
        >
          <Download className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>Download Receipt</span>
        </button>
      ) : undefined}
    >
      {downloaded && (
        <div
          role="status"
          className="rounded-sm bg-light-success-container text-light-on-success-container px-4 py-2.5 font-body text-body-sm flex flex-wrap items-center justify-between gap-2"
        >
          <span>
            Receipt {transaction.id} downloaded as text summary.
          </span>
          <button
            type="button"
            onClick={() => window.print()}
            className="font-label text-label-sm underline"
          >
            Print / Save PDF
          </button>
        </div>
      )}

      {/* Receipt Summary Card */}
      <section
        aria-label="Transaction Receipt"
        className="bg-light-surface-container-lowest border border-light-outline-variant rounded-md p-6 flex flex-col gap-5"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-light-outline-variant pb-4">
          <div>
            <span className="font-label text-label-sm text-light-on-surface-variant uppercase">
              Simulated Transaction Receipt
            </span>
            <h2 className="font-display text-display-md text-light-on-surface tabular-nums mt-1">
              {formatINR(transaction.amount)}
            </h2>
            <p className="font-body text-body-sm text-light-on-surface-variant mt-0.5">
              {transaction.direction === 'incoming' ? 'Received from' : 'Counterparty'}{' '}
              <strong className="font-medium text-light-on-surface">
                {transaction.counterparty}
              </strong>{' '}
              (<span className="font-mono text-mono-sm">{transaction.identifier}</span>)
            </p>
          </div>
          <div className="self-start">
            <StatusBadge status={transaction.status} />
          </div>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 font-body text-body-sm">
          <div className="flex flex-col gap-0.5">
            <dt className="text-light-on-surface-variant">Transaction Reference</dt>
            <dd className="font-mono text-mono-sm text-light-on-surface">
              {transaction.id}
            </dd>
          </div>
          <div className="flex flex-col gap-0.5">
            <dt className="text-light-on-surface-variant">Timestamp</dt>
            <dd className="font-mono text-mono-sm text-light-on-surface tabular-nums">
              {transaction.timestamp}
            </dd>
          </div>
          <div className="flex flex-col gap-0.5">
            <dt className="text-light-on-surface-variant">Source Account</dt>
            <dd className="font-mono text-mono-sm text-light-on-surface">
              {transaction.sourceAccount}
            </dd>
          </div>
          <div className="flex flex-col gap-0.5">
            <dt className="text-light-on-surface-variant">Channel</dt>
            <dd className="text-light-on-surface font-medium">
              {transaction.channel}
            </dd>
          </div>
          {transaction.note && (
            <div className="flex flex-col gap-0.5 sm:col-span-2">
              <dt className="text-light-on-surface-variant">Note</dt>
              <dd className="text-light-on-surface">{transaction.note}</dd>
            </div>
          )}
        </dl>

        <div className="border-t border-light-outline-variant pt-4 flex flex-col gap-2">
          <h3 className="font-label text-label-sm text-light-on-surface-variant uppercase">
            XGBoost V2 Screening Audit
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-light-surface-container-low border border-light-outline-variant rounded p-3 font-body text-body-sm">
            <div>
              <span className="text-light-on-surface-variant block">
                ML Risk Score
              </span>
              <span
                className={`font-mono text-mono-sm font-medium tabular-nums ${getScoreTextClass(
                  transaction.mlScore
                )}`}
              >
                {transaction.mlScore?.toFixed(2) ?? "—"}
              </span>
            </div>
            <div>
              <span className="text-light-on-surface-variant block">
                Behavioural Flag
              </span>
              <span className="text-light-on-surface font-medium">
                {transaction.behaviouralFlags.join(', ')}
              </span>
            </div>
            <div>
              <span className="text-light-on-surface-variant block">
                Decision Attribution
              </span>
              <span className="text-light-on-surface font-medium">
                {transaction.decisionAttribution}
              </span>
            </div>
          </div>
        </div>

        <div className="pt-1 flex flex-wrap items-center justify-between gap-2 text-body-sm">
          <Link
            to="/customer/history"
            className="font-label text-label-sm text-light-primary hover:underline"
          >
            Back to Transaction History
          </Link>
          {transaction.status === 'Under Review' && (
            <Link
              to="/customer/verification"
              className="font-label text-label-sm text-light-warning hover:underline"
            >
              Verify this transfer in Verification Queue
            </Link>
          )}
        </div>
      </section>
    </CustomerLayout>
  );
}
