import type { UserProfile, Transaction } from '@/src/types/banking';

export const TOKEN_KEY = 'userbank_session';
export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}
async function call<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = sessionStorage.getItem(TOKEN_KEY);
  const response = await fetch('/api/portal' + path, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}), ...options.headers },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(data.error || 'Backend unavailable. Check Flask and Docker.', response.status);
  return data as T;
}
const post = <T,>(path: string, payload: unknown) => call<T>(path, { method: 'POST', body: JSON.stringify(payload) });
export const api = {
    requestRegistrationOtp: (email: string) =>
    post<{ message: string; expires_in?: number }>(
      '/auth/register/otp',
      { email }
    ),

  register: (
    name: string,
    email: string,
    password: string,
    pin: string,
    otp: string
  ) =>
    post<{ message: string; upiVpa: string }>(
      '/auth/register',
      { name, email, password, pin, otp }
    ),
  login: (email: string, password: string) => post<{user: UserProfile; token: string}>('/auth/login', {email, password}),
  me: () => call<{user: UserProfile}>('/auth/me'),
  logout: () => post('/auth/logout', {}),
  state: () => call<{balance: number | null; held: number; transactions: Transaction[]; limit: number}>('/state'),
  verify: (vpa: string) => call<{name: string}>('/upi/verify?vpa=' + encodeURIComponent(vpa)),
  upi: (vpa: string, amount: number, note: string) => post<{transaction: Transaction; message: string}>('/transfers/upi', {vpa, amount, note}),
  atm: (amount: number, pin: string) => post<{transaction: Transaction; message: string}>('/atm/simulate', {amount, pin}),
  requestOtp: (id: string, outcome: 'Approved' | 'Rejected') =>
  post<{ message: string; expires_in: number }>(
    '/transactions/' + encodeURIComponent(id) + '/otp',
    { outcome }
  ),

decide: (
  id: string,
  outcome: 'Approved' | 'Rejected',
  otp: string
) =>
  post(
    '/transactions/' + encodeURIComponent(id) + '/decision',
    { outcome, otp }
  ),
};
