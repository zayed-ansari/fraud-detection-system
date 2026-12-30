import { CheckCircle2, Clock, ShieldAlert, XCircle } from 'lucide-react';
import type { TransactionStatus } from '@/src/types/banking';

interface StatusBadgeProps {
  status: TransactionStatus | 'Ready';
  label?: string;
  showIcon?: boolean;
}

export function StatusBadge({
  status,
  label,
  showIcon = true,
}: StatusBadgeProps) {
  const text = label || status;

  if (status === 'Approved' || status === 'Ready') {
    return (
      <span
        role="status"
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-sm bg-light-success-container text-light-on-success-container font-label text-label-sm whitespace-nowrap shrink-0"
      >
        {showIcon && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />}
        <span>{text}</span>
      </span>
    );
  }

  if (status === 'Under Review') {
    return (
      <span
        role="status"
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-sm bg-light-warning-container text-light-on-warning-container font-label text-label-sm whitespace-nowrap shrink-0"
      >
        {showIcon && <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />}
        <span>{text}</span>
      </span>
    );
  }

  if (status === 'Awaiting Screening') {
    return (
      <span
        role="status"
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-sm bg-light-info-container text-light-on-info-container font-label text-label-sm whitespace-nowrap shrink-0"
      >
        {showIcon && <Clock className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />}
        <span>{text}</span>
      </span>
    );
  }

  return (
    <span
      role="status"
      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-sm bg-light-error-container text-light-on-error-container font-label text-label-sm whitespace-nowrap shrink-0"
    >
      {showIcon && <XCircle className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />}
      <span>{text}</span>
    </span>
  );
}

export function CountBadge({ count }: { count: number }) {
  return (
    <span
      role="status"
      className="inline-flex items-center justify-center min-w-[24px] px-2 py-0.5 rounded-full bg-light-error-container text-light-on-error-container font-label text-label-sm tabular-nums"
    >
      {count}
    </span>
  );
}
