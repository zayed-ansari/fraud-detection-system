import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { api, ApiError, TOKEN_KEY } from '@/src/services/api';
import type { UserProfile, Transaction, DecisionMaker } from '@/src/types/banking';

type Snapshot = Awaited<ReturnType<typeof api.state>>;
const initial: Snapshot = { balance: null, held: 0, transactions: [], limit: 500 };
function useBankState() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [snapshot, setSnapshot] = useState(initial);
  const [error, setError] = useState('');
  const [readIds, setReadIds] = useState<string[]>([]);
  const [dataLoaded, setDataLoaded] = useState(false);
  const generation = useRef(0);
  const requestId = useRef(0);

  function clear() {
    generation.current++;
    sessionStorage.removeItem(TOKEN_KEY);
    setUser(null); setSnapshot(initial); setReadIds([]); setDataLoaded(false);
  }
  async function refresh() {
    const gen = generation.current, req = ++requestId.current;
    try {
      const state = await api.state();
      if (gen === generation.current && req === requestId.current) {
        setSnapshot(state); setError(''); setDataLoaded(true);
      }
    } catch (e) {
      if (gen !== generation.current || req !== requestId.current) return;
      if (e instanceof ApiError && e.status === 401) clear();
      else setError(e instanceof Error ? e.message : 'Backend unavailable.');
    }
  }
  useEffect(() => {
    let live = true;
    async function restore() {
      if (sessionStorage.getItem(TOKEN_KEY)) {
        try { const res = await api.me(); if (live) setUser(res.user); }
        catch { if (live) clear(); }
      }
      if (live) setLoading(false);
    }
    void restore();
    return () => { live = false; };
  }, []);
  useEffect(() => {
    if (!user) return;
    void refresh();
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(timer);
  }, [user]);
  async function login(email: string, password: string) {
    const res = await api.login(email, password);
    clear(); sessionStorage.setItem(TOKEN_KEY, res.token); setUser(res.user); setError('');
    return res.user;
  }
  async function logout() {
    try { await api.logout(); } finally { clear(); setError(''); }
  }
  async function submitUpiTransfer(vpa: string, amount: number, note: string) {
    const result = await api.upi(vpa, amount, note); await refresh(); return result;
  }
  async function simulateAtmWithdrawal(amount: number, pin: string) {
    const result = await api.atm(amount, pin); await refresh(); return result;
  }
  async function resolveTransactionDecision(
    id: string,
    outcome: 'Approved' | 'Rejected',
    otp: string
  ) {
    try {
      await api.decide(id, outcome, otp);
      await refresh();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : 'Decision failed.'
      );

      await refresh();
      throw e;
    }
  }
  const transactions = snapshot.transactions;
  const reviewQueue = transactions.filter(t => t.status === 'Under Review');
  const alerts = transactions.filter(t => t.direction === 'outgoing' && (t.status === 'Under Review' || t.behaviouralFlags.length > 0 || t.decidedBy === 'Timeout Agent'));
  const auditLogs = transactions.filter(t => t.status === 'Approved' || t.status === 'Rejected').map(t => ({
    id: t.id, decidedAt: t.decidedAt, transactionId: t.id, channel: t.channelCategory,
    amount: t.amount, mlScore: t.mlScore, decidedBy: t.decidedBy,
    finalStatus: t.status as 'Approved' | 'Rejected', reason: t.reason,
  }));
  const count = (maker: DecisionMaker) => auditLogs.filter(t => t.decidedBy === maker).length;
  const attributionCounts = {automated: count('Automated Screening'), user: count('User'), timeoutAgent: count('Timeout Agent'), analyst: count('Risk Analyst'), validation: count('Validation')};
  return { user, loading, dataLoaded, error, balance: snapshot.balance, held: snapshot.held, limit: snapshot.limit, transactions, reviewQueue, alerts, auditLogs, attributionCounts,
    pendingAlertCount: reviewQueue.length, adminQueueCount: reviewQueue.length, timeoutCountdownSec: reviewQueue[0]?.timeoutRemainingSec ?? 0,
    readIds, markAllAlertsRead: () => setReadIds(alerts.map(t => t.id)), login, logout, refresh, submitUpiTransfer, simulateAtmWithdrawal, resolveTransactionDecision };
}
const BankContext = createContext<ReturnType<typeof useBankState> | null>(null);
export function BankProvider({children}: {children: ReactNode}) {
  const state = useBankState();
  return <BankContext.Provider value={state}>{children}</BankContext.Provider>;
}
export function useBank() {
  const ctx = useContext(BankContext);
  if (!ctx) throw new Error('BankProvider missing');
  return ctx;
}
