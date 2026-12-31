import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { useBank } from '@/src/context/BankContext';

export function LoginPage() {
  const { user, loading, login } = useBank();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(''); setBusy(true);
    try {
      const profile = await login(email, password);
      navigate(profile.role === 'admin' ? '/admin/live-monitor' : '/customer/overview', {replace: true});
    } catch (e) { setError(e instanceof Error ? e.message : 'Sign in failed'); }
    finally { setBusy(false); }
  }
  if (loading) return <div className="p-8">Checking session…</div>;
  if (user) return <Navigate to={user.role === 'admin' ? '/admin/live-monitor' : '/customer/overview'} replace />;
  return <div className="min-h-screen flex items-center justify-center bg-light-background p-6">
    <div className="w-full max-w-md flex flex-col gap-6">
      <div className="text-center">
        <div className="mx-auto w-10 h-10 bg-light-primary text-light-on-primary rounded-md grid place-items-center font-semibold">U</div>
        <h1 className="font-headline text-headline-md mt-4">UserBank</h1>
        <p className="text-body-sm text-light-on-surface-variant">Banking simulation · Real-time fraud detection</p>
      </div>
      <form onSubmit={submit} className="bg-white border border-light-outline-variant rounded-lg p-6 flex flex-col gap-4">
        <h2 className="font-headline text-headline-md">Sign in to your account</h2>
        <label className="flex flex-col gap-1 text-label-sm">Email address or existing account ID<input className="portal-input" autoComplete="username" value={email} onChange={e=>setEmail(e.target.value)} required /></label>
        <label className="flex flex-col gap-1 text-label-sm">Password<input className="portal-input" type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required /></label>
        {error && <p role="alert" className="text-light-error text-body-sm">{error}</p>}
        <button disabled={busy} className="portal-button">{busy ? 'Signing in…' : 'Sign In'}</button>
      </form>
      <p className="text-center text-body-sm">
  Don't have an account?{' '}
  <Link
    to="/register"
    className="font-semibold text-light-primary underline"
  >
    Create a demo account
  </Link>
</p>

<p className="text-center text-body-sm text-light-on-surface-variant">
  UserBank is a banking simulation. No real money is transferred.
</p>
    </div>
  </div>;
}
