export function formatINR(amount: number, includeDecimals = true): string {
  const formatted = amount.toLocaleString('en-IN', {
    minimumFractionDigits: includeDecimals ? 2 : 0,
    maximumFractionDigits: includeDecimals ? 2 : 0,
  });
  return `₹${formatted}`;
}

export function formatCountdown(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function formatCountdownVerbose(totalSeconds: number): string {
  const clamped = Math.max(0, Math.floor(totalSeconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, '0')}m ${String(secs).padStart(2, '0')}s`;
}

export function getScoreTone(score: number): 'error' | 'warning' | 'success' {
  if (score >= 0.75) return 'error';
  if (score >= 0.5) return 'warning';
  return 'success';
}

export function getScoreTextClass(score: number | null): string {
  if (score === null) return "text-light-on-surface-variant";
  const tone = getScoreTone(score);
  if (tone === 'error') return 'text-light-error';
  if (tone === 'warning') return 'text-light-warning';
  return 'text-light-success';
}

