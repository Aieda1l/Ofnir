import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert, ShieldCheck } from 'lucide-react';
import { cn, humanizeToken } from '../lib/format';

export function RiskGatePill({ status, className }: { status: string; className?: string }) {
  const upper = (status || 'INSUFFICIENT_DATA').toUpperCase();
  if (upper === 'VETO') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide',
          'border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] text-[var(--semantic-bear)]',
          className,
        )}
      >
        <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        VETO
      </span>
    );
  }
  if (upper === 'CAUTION') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide',
          'border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] text-[var(--semantic-caution)]',
          className,
        )}
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        CAUTION
      </span>
    );
  }
  if (upper === 'CLEAR') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide',
          'border-[var(--semantic-bull-border)] bg-[var(--semantic-bull-soft)] text-[var(--semantic-bull)]',
          className,
        )}
      >
        <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        CLEAR
      </span>
    );
  }
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide',
        'border-[var(--border-strong)] bg-[var(--surface-subtle)] text-[var(--ink-secondary)]',
        className,
      )}
    >
      <HelpCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      INSUFFICIENT DATA
    </span>
  );
}

export function VerificationPill({ status }: { status: string }) {
  if (status === 'verified' || status === 'verified_numeric') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[var(--semantic-bull-border)] bg-[var(--semantic-bull-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--semantic-bull)]">
        <CheckCircle2 className="h-3 w-3 shrink-0" aria-hidden="true" />
        Verified Math
      </span>
    );
  }
  if (status === 'qualitative_grounded') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[var(--border-strong)] bg-[var(--accent-blue-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--accent-blue)]">
        <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
        Filing Cited
      </span>
    );
  }
  if (status === 'mismatch' || status === 'numeric_mismatch') {
    return (
      <span className="inline-flex items-center gap-1 rounded border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--semantic-bear)]">
        <ShieldAlert className="h-3 w-3 shrink-0" aria-hidden="true" />
        Numeric Mismatch
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded border border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] px-2 py-0.5 text-[11px] font-semibold text-[var(--semantic-caution)]">
      <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
      {humanizeToken(status || 'unverified')}
    </span>
  );
}

export function TierBadge({
  label,
  tone = 'neutral',
}: {
  label: string;
  tone?: 'bull' | 'bear' | 'caution' | 'blue' | 'neutral';
}) {
  const toneClasses: Record<string, string> = {
    bull: 'border-[var(--semantic-bull-border)] bg-[var(--semantic-bull-soft)] text-[var(--semantic-bull)]',
    bear: 'border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] text-[var(--semantic-bear)]',
    caution:
      'border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] text-[var(--semantic-caution)]',
    blue: 'border-[var(--border-strong)] bg-[var(--accent-blue-soft)] text-[var(--accent-blue)]',
    neutral: 'border-[var(--border-hairline)] bg-[var(--surface-subtle)] text-[var(--ink-secondary)]',
  };
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium',
        toneClasses[tone],
      )}
    >
      {label}
    </span>
  );
}