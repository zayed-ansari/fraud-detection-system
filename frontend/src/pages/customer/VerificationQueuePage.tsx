import { useState } from 'react';
import { api } from '@/src/services/api';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { TransactionTable } from '@/src/components/ui/TransactionTable';
import { useBank } from '@/src/context/BankContext';
import { formatCountdown, formatINR } from '@/src/utils/formatters';

export function VerificationQueuePage() {
  const {
    reviewQueue,
    transactions,
    resolveTransactionDecision
  } = useBank();

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [otp, setOtp] = useState('');

  const [challenge, setChallenge] = useState<{
    id: string;
    outcome: 'Approved' | 'Rejected';
  } | null>(null);

  // Request verification code
  async function requestCode(
    id: string,
    outcome: 'Approved' | 'Rejected'
  ) {
    setBusy(true);
    setError('');

    try {
      await api.requestOtp(id, outcome);

      setChallenge({ id, outcome });
      setOtp('');

    } catch (e) {
      setError((e as Error).message);

    } finally {
      setBusy(false);
    }
  }

  // Verify OTP and resolve transaction
  async function decide() {
    if (!challenge) return;

    setBusy(true);
    setError('');

    try {
      await resolveTransactionDecision(
        challenge.id,
        challenge.outcome,
        otp
      );

      setChallenge(null);
      setOtp('');

    } catch (e) {
      setError((e as Error).message);

    } finally {
      setBusy(false);
    }
  }

  return (
    <CustomerLayout title="Transaction Verification">

      {error && (
        <p role="alert" className="text-light-error">
          {error}
        </p>
      )}

      {reviewQueue.length === 0 && (
        <div className="portal-panel">
          No transactions awaiting your verification.
        </div>
      )}

      {reviewQueue.map(t => (
        <section
          key={t.id}
          className="portal-panel flex flex-col gap-4"
        >
          <div className="flex justify-between flex-wrap gap-2">

            <StatusBadge status={t.status} />

            <span className="text-light-warning font-mono">
              Time remaining{' '}
              {formatCountdown(t.timeoutRemainingSec ?? 0)}
            </span>

          </div>

          <h2 className="font-display text-display-md">
            {formatINR(t.amount)}
          </h2>

          <p>
            {t.counterparty} · {t.identifier}
          </p>

          <p className="text-body-sm font-mono break-all">
            {t.id}
          </p>

          <div className="grid sm:grid-cols-3 gap-3 bg-light-surface-container-low p-4 rounded">

            <div>
              <div className="text-label-sm">ML score</div>
              {t.mlScore?.toFixed(4) ?? '—'}
            </div>

            <div>
              <div className="text-label-sm">Velocity</div>
              {t.velocity ?? '—'}
            </div>

            <div>
              <div className="text-label-sm">Account drain</div>
              {
                t.drainPct != null
                  ? t.drainPct.toFixed(2) + '%'
                  : '—'
              }
            </div>

          </div>

          <p className="text-body-sm">
            Reasons: {t.behaviouralFlags.join('; ') || '—'}
          </p>

          {/* OTP verification section */}

          {challenge?.id === t.id ? (

            <div className="flex flex-col gap-3 mt-3">

              <h3 className="font-semibold">
                Confirm {
                  challenge.outcome === 'Approved'
                    ? 'approval'
                    : 'rejection'
                }
              </h3>

              <p className="text-sm text-gray-600">
                Enter the verification code sent to your
                registered email.
              </p>

              <input
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                aria-label="Transaction verification OTP"
                maxLength={6}
                placeholder="Enter 6-digit OTP"
                value={otp}
                onChange={e =>
                  setOtp(e.target.value.replace(/\D/g, ''))
                }
                className="portal-input max-w-xs"
              />

              <div className="flex flex-wrap gap-2">

                <button
                  className="portal-button"
                  disabled={
                    busy ||
                    otp.length !== 6 ||
                    (t.timeoutRemainingSec ?? 0) <= 0
                  }
                  onClick={() => void decide()}
                >
                  {busy ? 'Verifying...' : 'Verify & Confirm'}
                </button>

                <button
                  className="px-3 py-2 text-sm underline"
                  disabled={
                    busy ||
                    (t.timeoutRemainingSec ?? 0) <= 0
                  }
                  onClick={() =>
                    void requestCode(t.id, challenge.outcome)
                  }
                >
                  Resend OTP
                </button>

                <button
                  className="px-3 py-2 text-sm"
                  disabled={busy}
                  onClick={() => {
                    setChallenge(null);
                    setOtp('');
                    setError('');
                  }}
                >
                  Cancel
                </button>

              </div>

            </div>

          ) : (

            <div className="flex flex-wrap gap-2">

              <button
                className="portal-button"
                disabled={
                  busy ||
                  (t.timeoutRemainingSec ?? 0) <= 0
                }
                onClick={() =>
                  void requestCode(t.id, 'Approved')
                }
              >
                {busy ? 'Please wait...' : 'Approve transaction'}
              </button>

              <button
                className="portal-danger disabled:opacity-50"
                disabled={
                  busy ||
                  (t.timeoutRemainingSec ?? 0) <= 0
                }
                onClick={() =>
                  void requestCode(t.id, 'Rejected')
                }
              >
                Reject transaction
              </button>

            </div>

          )}

        </section>
      ))}

      <h2 className="font-headline text-headline-md">
        Past verification decisions
      </h2>

      <TransactionTable
        customer
        rows={transactions.filter(t =>
          t.direction === 'outgoing' &&
          (
            t.status === 'Approved' ||
            t.status === 'Rejected'
          ) &&
          (
            t.behaviouralFlags.length > 0 ||
            t.decidedBy === 'User' ||
            t.decidedBy === 'Timeout Agent'
          )
        )}
      />

    </CustomerLayout>
  );
}