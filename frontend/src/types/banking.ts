export type UserRole = 'customer' | 'admin';

export type TransactionStatus =
  | 'Awaiting Screening'
  | 'Under Review'
  | 'Approved'
  | 'Rejected';

export type ChannelCategory = 'UPI' | 'ATM';

export type DecisionMaker =
  | 'Automated Screening'
  | 'User'
  | 'Timeout Agent'
  | 'Risk Analyst'
  | 'Validation'
  | 'Pending';

export interface UserProfile {
  id: string;
  name: string;
  initials: string;
  email: string;
  role: UserRole;
  accountLabel: string;
  accountNumberMasked: string;
  ifsc?: string;
  upiVpa: string;
  mobileMasked?: string;
  cardMasked?: string;
  kycVerified?: boolean;
  title?: string;
}

export interface Transaction {
  id: string;
  utr: string;
  counterparty: string;
  identifier: string;
  channel: string;
  channelCategory: ChannelCategory;
  sourceAccount: string;
  timestamp: string;
  amount: number;
  status: TransactionStatus;
  mlScore: number | null;
  behaviouralFlags: string[];
  decisionAttribution: string;
  decidedBy: DecisionMaker;
  note?: string;
  drainPct?: number;
  velocity?: string;
  timeoutRemainingSec?: number;
  latencyMs?: number;
  direction: "incoming" | "outgoing";
  decidedAt: string;
  reason: string;
}

export interface AuditLogEntry {
  id: string;
  decidedAt: string;
  transactionId: string;
  channel: ChannelCategory;
  amount: number;
  mlScore: number | null;
  decidedBy: DecisionMaker;
  finalStatus: 'Approved' | 'Rejected';
  reason: string;
}

