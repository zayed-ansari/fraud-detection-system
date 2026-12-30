import { Link } from 'react-router-dom';
import { StatusBadge } from './StatusBadge';
import { formatINR, formatCountdown } from '@/src/utils/formatters';
import type { Transaction } from '@/src/types/banking';
export function TransactionTable({rows, customer=false, showTimeout=false}: {rows:Transaction[]; customer?:boolean; showTimeout?:boolean}) {
  return <div className="overflow-x-auto bg-white rounded-md border border-light-outline-variant">
    <table className="w-full text-left text-body-sm">
      <thead className="bg-light-surface-container-low text-light-on-surface-variant text-label-sm uppercase"><tr>{['Transaction ID','Source account','Counterparty','Amount','ML score','Risk reasons','Status',showTimeout?'Deadline':'Decision',...(customer?['Details']:[])].map(x=><th key={x} className="p-3 whitespace-nowrap">{x}</th>)}</tr></thead>
      <tbody className="divide-y divide-light-outline-variant">
        {!rows.length && <tr><td colSpan={customer?9:8} className="text-center p-6 text-light-on-surface-variant">No matching transactions.</td></tr>}
        {rows.map(t=><tr key={t.id}>
          <td className="p-3 font-mono text-mono-sm whitespace-nowrap" title={t.id}>{t.id.slice(0,12)}…<div className="text-light-on-surface-variant">{t.channelCategory}</div></td>
          <td className="p-3 font-mono whitespace-nowrap">{t.sourceAccount}</td>
          <td className="p-3">{t.counterparty}<div className="text-light-on-surface-variant">{t.identifier}</div></td>
          <td className="p-3 whitespace-nowrap">{customer?(t.direction==='incoming'?'+':'−'):''}{formatINR(t.amount)}</td>
          <td className="p-3 font-mono">{t.mlScore?.toFixed(4) ?? '—'}</td>
          <td className="p-3 min-w-32">{t.behaviouralFlags.join('; ') || '—'}</td>
          <td className="p-3"><StatusBadge status={t.status}/></td>
          <td className="p-3">{showTimeout ? formatCountdown(t.timeoutRemainingSec??0) : t.decisionAttribution}</td>
          {customer && <td className="p-3"><Link to={'/customer/transactions/'+t.id} className="underline">View</Link></td>}
        </tr>)}
      </tbody>
    </table>
  </div>;
}
