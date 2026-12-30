import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { StatusBadge } from '@/src/components/ui/StatusBadge';
import { useBank } from '@/src/context/BankContext';
import { formatINR, formatCountdown } from '@/src/utils/formatters';
export function NotificationCentrePage() {
  const {alerts, readIds, markAllAlertsRead}=useBank();
  const [mode,setMode]=useState('all');
  const items=alerts.filter(t=>mode==='all'||(mode==='action'?t.status==='Under Review':t.status!=='Under Review'));
  return <CustomerLayout title="Notification Centre">
    <div className="flex items-center justify-between gap-3 flex-wrap">
      <div className="flex gap-1">{[['all','All alerts'],['action','Action required'],['resolved','Resolved']].map(([id,label])=><button key={id} className={mode===id?'portal-button':'px-3 py-2 text-body-sm'} onClick={()=>setMode(id)}>{label}</button>)}</div>
      <button className="text-body-sm underline" onClick={markAllAlertsRead}>Mark all read (this session)</button>
    </div>
    {items.length===0&&<div className="portal-panel">No matching alerts.</div>}
    {items.map(t=><section className="portal-panel flex flex-col gap-2" key={t.id}>
      <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">{!readIds.includes(t.id)&&<span className="text-light-primary mr-2">●</span>}{t.status==='Under Review'?'Verification required':t.status==='Rejected'?'Transaction rejected':'Transaction resolved'} — {formatINR(t.amount)}</h2><StatusBadge status={t.status}/></div>
      <p className="text-body-sm">{t.counterparty} · {t.timestamp}</p>
      <p className="text-body-sm text-light-on-surface-variant">ML score {t.mlScore?.toFixed(4)??'—'} · {t.behaviouralFlags.join('; ')||t.reason}</p>
      <div className="flex items-center gap-3">{t.status==='Under Review'&&<Link className="portal-button" to="/customer/verification">Verify · {formatCountdown(t.timeoutRemainingSec??0)}</Link>}<Link className="underline text-body-sm" to={'/customer/transactions/'+t.id}>View details</Link></div>
    </section>)}
  </CustomerLayout>;
}
