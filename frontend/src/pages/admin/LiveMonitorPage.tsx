import { AdminLayout } from '@/src/components/layouts/AdminLayout';
import { TransactionTable } from '@/src/components/ui/TransactionTable';
import { useBank } from '@/src/context/BankContext';
import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

export function LiveMonitorPage() {
  const {
  transactions,
  limit,
  reviewQueue,
  attributionCounts,
  dataLoaded
} = useBank();
const location = useLocation();

useEffect(() => {
  if (!dataLoaded || !location.hash) return;

  const sectionId = location.hash.slice(1);
  const section = document.getElementById(sectionId);

  section?.scrollIntoView({
    behavior: 'smooth',
    block: 'start'
  });

}, [location.hash, location.key, dataLoaded]);

  const stats=[['Loaded transactions',transactions.length],['Approved',transactions.filter(t=>t.status==='Approved').length],['Rejected',transactions.filter(t=>t.status==='Rejected').length],['Pending / review',transactions.filter(t=>t.status==='Under Review'||t.status==='Awaiting Screening').length]] as const;
  
  return <AdminLayout title="Fraud Monitor">
    <p className="text-body-sm text-light-on-surface-variant">Latest {limit} ledger records · Refreshes every 2.5 seconds</p>
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{stats.map(([label,n])=><div className="portal-panel" key={label}><h2 className="text-label-sm uppercase text-light-on-surface-variant">{label}</h2><p className="font-display text-display-md mt-1">{n}</p></div>)}</div>
    <section className="grid md:grid-cols-2 gap-4">
      <div className="portal-panel"><h2 className="font-headline text-title-md mb-3">Decision attribution</h2>
        {Object.entries({'Automated screening':attributionCounts.automated,'Customer':attributionCounts.user,'Timeout agent':attributionCounts.timeoutAgent,'Validation':attributionCounts.validation}).map(([name,n])=><div key={name} className="mb-3"><div className="flex justify-between text-body-sm"><span>{name}</span><span>{n}</span></div><div className="h-2 bg-light-surface-container-low rounded"><div className="h-2 bg-light-primary rounded" style={{width:(transactions.length?n/transactions.length*100:0)+'%'}}/></div></div>)}
      </div>
      <div className="portal-panel scroll-mt-20" id="timeout-agent"> <h2 className="font-headline text-title-md">Timeout agent</h2><p className="mt-3">Pending review: {reviewQueue.length}</p><p>Auto-rejected: {attributionCounts.timeoutAgent}</p><p className="text-body-sm text-light-on-surface-variant mt-2">Counts come from stored decisions, not process health. Deadlines are enforced by the backend agent.</p></div>
    </section>
    <h2 className="font-headline text-headline-md">Transaction stream</h2>
    <TransactionTable rows={transactions}/>
    <section id="velocity-rules" className="portal-panel scroll-mt-20"><h2 className="font-headline text-title-md">Risk signals</h2><p className="text-body-sm mt-2">The streaming pipeline evaluates ML score, transaction velocity, account drain, beneficiary history and transaction time. Actual flags are displayed in the transaction stream. Rules are configured in Python, not in the browser.</p></section>
  </AdminLayout>;
}
