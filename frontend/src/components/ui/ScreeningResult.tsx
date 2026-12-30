import { Link } from 'react-router-dom';
import type { Transaction } from '@/src/types/banking';
import { StatusBadge } from './StatusBadge';
import { formatCountdown, formatINR } from '@/src/utils/formatters';
export function ScreeningResult({transaction: t, message}: {transaction?: Transaction; message?: string}) {
  return <section className="portal-panel flex flex-col gap-3 self-start">
    <h2 className="font-headline text-title-md">Screening outcome</h2>
    {message && <p className="text-body-sm text-light-on-surface-variant">{message}</p>}
    {!t ? <p className="text-body-sm text-light-on-surface-variant">Submit a transaction to see the actual screening result.</p> : <>
      <div><StatusBadge status={t.status}/></div>
      <p className="font-semibold">{formatINR(t.amount)}</p>
      <p className="text-body-sm">ML score: {t.mlScore?.toFixed(4) ?? 'Awaiting inference'}</p>
      <p className="text-body-sm">Risk reasons: {t.behaviouralFlags.join(', ') || '—'}</p>
      <p className="text-body-sm">Decision: {t.decisionAttribution}</p>
      {t.status === 'Under Review' && <Link className="portal-button text-center" to="/customer/verification">Review · {formatCountdown(t.timeoutRemainingSec ?? 0)}</Link>}
      <Link className="text-light-primary underline text-body-sm" to={'/customer/transactions/'+t.id}>View transaction</Link>
    </>}
  </section>;
}
