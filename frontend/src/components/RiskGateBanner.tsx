import { AlertTriangle, FileSearch, HelpCircle, ShieldAlert, ShieldCheck } from 'lucide-react';
import { cn, formatNumber } from '../lib/format';
import type { RiskGateResult } from '../lib/types';

interface RiskGateBannerProps {
  riskGate: RiskGateResult;
  onInspectEvidence?: (cacheRecordId: string, query?: string) => void;
}

export function RiskGateBanner({ riskGate, onInspectEvidence }: RiskGateBannerProps) {
  const status = (riskGate.status || 'INSUFFICIENT_DATA').toUpperCase();
  const isVeto = status === 'VETO';
  const isCaution = status === 'CAUTION';
  const isClear = status === 'CLEAR';

  const containerStyle = isVeto
    ? 'border-2 border-[var(--semantic-bear)] bg-[var(--semantic-bear-soft)] text-[var(--ink-primary)] shadow-sm'
    : isCaution
      ? 'border border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] text-[var(--ink-primary)]'
      : isClear
        ? 'border border-[var(--semantic-bull-border)] bg-[var(--semantic-bull-soft)] text-[var(--ink-primary)]'
        : 'border border-[var(--border-strong)] bg-[var(--surface-subtle)] text-[var(--ink-primary)]';

  const accentText = isVeto
    ? 'text-[var(--semantic-bear)]'
    : isCaution
      ? 'text-[var(--semantic-caution)]'
      : isClear
        ? 'text-[var(--semantic-bull)]'
        : 'text-[var(--ink-secondary)]';

  const Icon = isVeto
    ? ShieldAlert
    : isCaution
      ? AlertTriangle
      : isClear
        ? ShieldCheck
        : HelpCircle;

  const heading = isVeto
    ? 'HARD RISK GATE: VETO — NON-OVERRIDABLE'
    : isCaution
      ? 'HARD RISK GATE: CAUTION'
      : isClear
        ? 'HARD RISK GATE: CLEAR'
        : 'HARD RISK GATE: INSUFFICIENT DATA';

  return (
    <section
      aria-label={`Hard Risk Gate status ${status}`}
      role={isVeto ? 'alert' : 'region'}
      data-testid="risk-gate-banner"
      data-risk-status={status}
      className={cn('rounded-xl p-4 sm:p-5', containerStyle)}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <div className={cn('mt-0.5 shrink-0', accentText)}>
            <Icon className={isVeto ? 'h-6 w-6' : 'h-5 w-5'} aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className={cn('text-sm font-bold uppercase tracking-wider', accentText)}>
                {heading}
              </h2>
              {isVeto && (
                <span className="rounded bg-[#b91c1c] px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white">
                  Capital Preservation Block
                </span>
              )}
            </div>
            <p className="mt-1 text-sm text-[var(--ink-primary)]">{riskGate.summary}</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-3 text-xs font-medium text-[var(--ink-secondary)] tabular-nums">
          <span>Veto Flags: {riskGate.veto_count}</span>
          <span>Caution Flags: {riskGate.caution_count}</span>
        </div>
      </div>

      {riskGate.missing_required_inputs.length > 0 && (
        <div className="mt-3 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-card)] px-3 py-2 text-xs text-[var(--ink-secondary)]">
          <span className="font-semibold text-[var(--ink-primary)]">Missing Required Inputs: </span>
          {riskGate.missing_required_inputs.join(', ')}
        </div>
      )}

      {riskGate.flags.length > 0 && (
        <ul className="mt-3 space-y-2">
          {riskGate.flags.map((flag) => {
            const flagVeto = flag.severity.toUpperCase() === 'VETO';
            return (
              <li
                key={`${flag.code}-${flag.title}`}
                className="flex flex-col justify-between gap-2 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-card)] p-3 sm:flex-row sm:items-center"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={cn(
                        'rounded px-1.5 py-0.5 text-[11px] font-bold uppercase',
                        flagVeto
                          ? 'bg-[var(--semantic-bear-soft)] text-[var(--semantic-bear)]'
                          : 'bg-[var(--semantic-caution-soft)] text-[var(--semantic-caution)]',
                      )}
                    >
                      {flag.severity}
                    </span>
                    <span className="text-sm font-semibold text-[var(--ink-primary)]">
                      {flag.title}
                    </span>
                    {flag.metric_value !== null && (
                      <span className="text-xs text-[var(--ink-muted)] tabular-nums">
                        Measured: {formatNumber(flag.metric_value, 2)}
                        {flag.threshold !== null
                          ? ` (Threshold: ${formatNumber(flag.threshold, 2)})`
                          : ''}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-[var(--ink-secondary)]">{flag.detail}</p>
                </div>
                {flag.cache_record_id && onInspectEvidence && (
                  <button
                    type="button"
                    onClick={() =>
                      onInspectEvidence(flag.cache_record_id!, flag.filing_section ?? flag.title)
                    }
                    className="inline-flex min-h-[36px] shrink-0 items-center gap-1.5 self-start rounded-md border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-2.5 py-1.5 text-xs font-medium text-[var(--ink-primary)] hover:bg-[var(--surface-hover)] sm:self-center"
                  >
                    <FileSearch className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>{flag.filing_section || 'Inspect Evidence'}</span>
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}