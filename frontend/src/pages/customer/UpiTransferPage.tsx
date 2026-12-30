import { useState, type FormEvent } from 'react';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { useBank } from '@/src/context/BankContext';
import { api } from '@/src/services/api';
import { ScreeningResult } from '@/src/components/ui/ScreeningResult';
import { formatINR } from '@/src/utils/formatters';

export function UpiTransferPage() {
  const { user, balance, held, transactions, submitUpiTransfer } = useBank();
  const [vpa,setVpa] = useState(''), [verified,setVerified] = useState(''), [amount,setAmount] = useState(''), [note,setNote] = useState('');
  const [busy,setBusy] = useState(false), [error,setError] = useState(''), [message,setMessage] = useState(''), [id,setId] = useState('');
  async function verify() {
    setError(''); setVerified(''); setBusy(true);
    try { const result = await api.verify(vpa); setVerified(result.name); }
    catch(e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(''); setMessage('');
    try { const res = await submitUpiTransfer(vpa, Number(amount), note); setId(res.transaction.id); setMessage(res.message); }
    catch(e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return <CustomerLayout title="UPI Money Transfer">
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      <form onSubmit={submit} className="portal-panel lg:col-span-2 flex flex-col gap-4">
        <h2 className="font-headline text-headline-md">Send via UPI</h2>
        <p className="text-body-sm text-light-on-surface-variant">{user?.accountLabel} · Available {balance === null ? '—' : formatINR(Math.max(0,balance-held))}</p>
        <label className="text-label-sm">Recipient UPI ID<div className="flex gap-2 mt-1"><input className="portal-input" placeholder="test@paytm" value={vpa} disabled={busy} onChange={e=>{setVpa(e.target.value);setVerified('');}} required/><button type="button" className="portal-button" disabled={busy || !vpa.trim()} onClick={()=>void verify()}>Verify</button></div></label>
        {verified && <p className="text-light-success text-body-sm">Verified recipient: {verified}</p>}
        <label className="text-label-sm">Amount (₹)<input className="portal-input mt-1" type="number" step="0.01" min="0.01" value={amount} onChange={e=>setAmount(e.target.value)} required/></label>
        <label className="text-label-sm">Note (optional)<input className="portal-input mt-1" value={note} onChange={e=>setNote(e.target.value)} maxLength={200}/></label>
        {error && <p role="alert" className="text-light-error">{error}</p>}
        <button className="portal-button self-end" disabled={busy || !verified || !amount || held>0}>{busy ? 'Please wait…' : 'Submit transfer'}</button>
        {held>0 && <p className="text-body-sm text-light-warning">An outgoing transaction is already pending.</p>}
      </form>
      <ScreeningResult transaction={transactions.find(t=>t.id===id)} message={message}/>
    </div>
  </CustomerLayout>;
}
