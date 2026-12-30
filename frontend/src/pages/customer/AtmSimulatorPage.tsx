import { useState, type FormEvent } from 'react';
import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { useBank } from '@/src/context/BankContext';
import { ScreeningResult } from '@/src/components/ui/ScreeningResult';
import { formatINR } from '@/src/utils/formatters';

export function AtmSimulatorPage() {
  const {balance,held,transactions,simulateAtmWithdrawal} = useBank();
  const [amount,setAmount] = useState(''), [pin,setPin] = useState(''), [busy,setBusy] = useState(false), [error,setError] = useState(''), [message,setMessage] = useState(''), [id,setId] = useState('');
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(''); setMessage('');
    try {const res=await simulateAtmWithdrawal(Number(amount),pin);setId(res.transaction.id);setMessage(res.message);}
    catch(e){setError((e as Error).message);} finally{setBusy(false);setPin('');}
  }
  return <CustomerLayout title="ATM Withdrawal Simulator">
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      <form className="portal-panel lg:col-span-2 flex flex-col gap-4" onSubmit={submit}>
        <h2 className="font-headline text-headline-md">Simulate cash withdrawal</h2>
        <p className="text-body-sm text-light-on-surface-variant">Available {balance===null?'—':formatINR(Math.max(0,balance-held))}</p>
        <label className="text-label-sm">Terminal<input className="portal-input mt-1" value="ATM_001" readOnly/></label>
        <label className="text-label-sm">Withdrawal amount (₹)<input className="portal-input mt-1" type="number" min="0.01" step="0.01" value={amount} onChange={e=>setAmount(e.target.value)} required/></label>
        <label className="text-label-sm">4-digit portal ATM PIN<input className="portal-input mt-1" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} value={pin} onChange={e=>setPin(e.target.value)} required/></label>
        {error && <p role="alert" className="text-light-error">{error}</p>}
        <button className="portal-button" disabled={busy || held>0}>{busy?'Submitting…':'Request withdrawal'}</button>
        {held>0 && <p className="text-light-warning text-body-sm">An outgoing transaction is already pending.</p>}
      </form>
      <ScreeningResult transaction={transactions.find(t=>t.id===id)} message={message}/>
    </div>
  </CustomerLayout>;
}
