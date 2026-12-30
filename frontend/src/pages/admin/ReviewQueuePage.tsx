import { useState } from 'react';
import { AdminLayout } from '@/src/components/layouts/AdminLayout';
import { TransactionTable } from '@/src/components/ui/TransactionTable';
import { useBank } from '@/src/context/BankContext';
export function ReviewQueuePage() {
  const {reviewQueue,transactions}=useBank();
  const [search,setSearch]=useState(''), [channel,setChannel]=useState('all');
  const rows=reviewQueue.filter(t=>(channel==='all'||t.channelCategory===channel)&&[t.id,t.sourceAccount,t.counterparty].some(s=>s.toLowerCase().includes(search.toLowerCase())));
  return <AdminLayout title="Fraud Review Queue">
    <div className="grid sm:grid-cols-3 gap-4">
      {[['Under review',reviewQueue.length],['Awaiting screening',transactions.filter(t=>t.status==='Awaiting Screening').length],['Expiring within one minute',reviewQueue.filter(t=>(t.timeoutRemainingSec??Infinity)<=60).length]].map(([label,value])=><div className="portal-panel" key={label}><h2 className="text-label-sm uppercase">{label}</h2><p className="font-display text-display-md mt-1">{value}</p></div>)}
    </div>
    <div className="portal-panel flex flex-wrap gap-3 items-center"><input className="portal-input flex-1 min-w-48" placeholder="Search transaction or account" value={search} onChange={e=>setSearch(e.target.value)}/><select className="portal-input max-w-48" value={channel} onChange={e=>setChannel(e.target.value)}><option value="all">All channels</option><option>UPI</option><option>ATM</option></select></div>
    <p className="text-body-sm text-light-on-surface-variant">Read-only analyst queue. The customer or timeout agent resolves each review.</p>
    <TransactionTable rows={rows} showTimeout/>
  </AdminLayout>;
}
