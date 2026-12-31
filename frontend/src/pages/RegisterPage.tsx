import { useState, type FormEvent } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { api } from '@/src/services/api';
import { useBank } from '@/src/context/BankContext';

export function RegisterPage() {
  const { user, loading } = useBank();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [pin, setPin] = useState('');
  const [otp, setOtp] = useState('');

  const [verifiedEmail, setVerifiedEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [upiId, setUpiId] = useState('');

  async function requestCode() {
    setBusy(true);
    setError('');
    setMessage('');

    try {
      const result = await api.requestRegistrationOtp(email);

      setVerifiedEmail(email.trim().toLowerCase());
      setOtp('');
      setMessage(result.message);

    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError('');
    setBusy(true);

    try {
      const result = await api.register(
        name,
        email,
        password,
        pin,
        otp
      );

      setUpiId(result.upiVpa);
      setPassword('');
      setPin('');
      setOtp('');

    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return <div className="p-8">Checking session…</div>;
  }

  if (user) {
    return <Navigate
      to={user.role === 'admin'
        ? '/admin/live-monitor'
        : '/customer/overview'}
      replace
    />;
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-light-background p-6">
      <div className="w-full max-w-md flex flex-col gap-6">

        <div className="text-center">
          <div className="mx-auto w-10 h-10 bg-light-primary text-white rounded-md grid place-items-center font-semibold">
            U
          </div>

          <h1 className="font-headline text-headline-md mt-4">
            UserBank
          </h1>

          <p className="text-body-sm text-light-on-surface-variant">
            Banking simulation · Real-time fraud detection
          </p>
        </div>

        {upiId ? (
          <section className="portal-panel flex flex-col gap-4">
            <h2 className="font-headline text-headline-md text-light-success">
              Account created successfully
            </h2>

            <p>Your simulated opening balance is ₹1,00,000.</p>

            <div className="bg-light-surface-container-low p-3 rounded">
              <p className="text-label-sm">Your UPI ID</p>
              <p className="font-mono break-all">{upiId}</p>
            </div>

            <Link to="/login" className="portal-button text-center">
              Continue to sign in
            </Link>
          </section>
        ) : (
          <form
            onSubmit={submit}
            className="portal-panel flex flex-col gap-4"
          >
            <h2 className="font-headline text-headline-md">
              Create a demo account
            </h2>

            <label className="flex flex-col gap-1 text-label-sm">
              Full name
              <input
                className="portal-input"
                value={name}
                maxLength={80}
                onChange={e => setName(e.target.value)}
                required
              />
            </label>

            <label className="flex flex-col gap-1 text-label-sm">
              Email address
              <input
                className="portal-input"
                type="email"
                autoComplete="email"
                value={email}
                maxLength={150}
                disabled={busy}
                onChange={e => {
                  setEmail(e.target.value);
                  setVerifiedEmail('');
                  setOtp('');
                  setMessage('');
                }}
                required
              />
            </label>

            <label className="flex flex-col gap-1 text-label-sm">
              Password (min 10 characters)
              <input
                className="portal-input"
                type="password"
                autoComplete="new-password"
                value={password}
                minLength={10}
                maxLength={256}
                onChange={e => setPassword(e.target.value)}
                required
              />
            </label>

            <label className="flex flex-col gap-1 text-label-sm">
              Four-digit demo ATM PIN
              <input
                className="portal-input"
                type="password"
                inputMode="numeric"
                value={pin}
                pattern="[0-9]{4}"
                maxLength={4}
                onChange={e => setPin(e.target.value)}
                required
              />
            </label>

            <button
              type="button"
              className="portal-button"
              disabled={busy || !email.trim()}
              onClick={() => void requestCode()}
            >
              {verifiedEmail ? 'Resend verification code' : 'Send verification code'}
            </button>

            {message && (
              <p role="status" className="text-body-sm text-light-on-surface-variant">
                {message}
              </p>
            )}

            {verifiedEmail && (
              <label className="flex flex-col gap-1 text-label-sm">
                Email verification code
                <input
                  className="portal-input"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  pattern="[0-9]{6}"
                  value={otp}
                  onChange={e => setOtp(e.target.value)}
                  required
                />
              </label>
            )}

            {error && (
              <p role="alert" className="text-light-error text-body-sm">
                {error}
              </p>
            )}

            <button
              type="submit"
              className="portal-button"
              disabled={
                busy ||
                otp.length !== 6 ||
                verifiedEmail !== email.trim().toLowerCase()
              }
            >
              {busy ? 'Please wait…' : 'Create account'}
            </button>

            <p className="text-center text-body-sm">
              Already registered?{' '}
              <Link to="/login" className="underline">
                Sign in
              </Link>
            </p>
          </form>
        )}

        <p className="text-center text-body-sm text-light-on-surface-variant">
          For demonstration only. No real money is involved.
          Do not reuse real banking credentials.
        </p>

      </div>
    </div>
  );
}