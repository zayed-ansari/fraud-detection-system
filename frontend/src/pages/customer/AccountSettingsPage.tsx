import { CustomerLayout } from '@/src/components/layouts/CustomerLayout';
import { useBank } from '@/src/context/BankContext';
export function AccountSettingsPage() {
  const {user}=useBank();
  return <CustomerLayout title="Account Settings">
    <section className="portal-panel flex flex-col gap-4">
      <h2 className="font-headline text-headline-md">Profile & account details</h2>
      <dl className="grid sm:grid-cols-2 gap-4">
        {Object.entries({'Account holder':user?.name,'Login':user?.email,'Account ID':user?.accountLabel,'UPI ID':user?.upiVpa || 'Not assigned'}).map(([key,value])=><div key={key}><dt className="text-body-sm text-light-on-surface-variant">{key}</dt><dd className="font-medium">{value}</dd></div>)}
      </dl>
      <p className="text-body-sm text-light-on-surface-variant">Credentials are managed by the local project operator. This account uses simulated funds.</p>
    </section>
  </CustomerLayout>;
}
