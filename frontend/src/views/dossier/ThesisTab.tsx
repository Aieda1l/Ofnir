import { BookmarkPlus, CheckCircle2 } from 'lucide-react';
import { TierBadge } from '../../components/StatusBadge';
import { formatDate, formatPercent, humanizeToken } from '../../lib/format';
import type { ThesisListResponse } from '../../lib/types';

interface ThesisTabProps {
  ticker: string;
  theses: ThesisListResponse | null;
  onOpenThesisDialog: () => void;
}

export function ThesisTab({ ticker, theses, onOpenThesisDialog }: ThesisTabProps) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
        <div>
          <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
            Immutable Thesis Journal &amp; Health Monitor
          </h2>
          <p className="text-xs text-[var(--ink-secondary)]">
            Each checkpoint preserves exact valuation context and falsifiable invalidation rules.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenThesisDialog}
          className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-3.5 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
          New Checkpoint
        </button>
      </div>

      {theses?.latest_health && (
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-[var(--accent-blue)]" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-[var(--ink-primary)]">
                Latest Health Check (v{theses.latest_health.checkpoint_version})
              </h3>
            </div>
            <TierBadge
              label={humanizeToken(theses.latest_health.impact_status)}
              tone={
                theses.latest_health.impact_status === 'invalidated'
                  ? 'bear'
                  : theses.latest_health.impact_status === 'weakened'
                    ? 'caution'
                    : 'bull'
              }
            />
          </div>
          <p className="mt-2 text-xs text-[var(--ink-secondary)]">{theses.latest_health.rationale}</p>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            <TierBadge label={`Recommended: ${theses.latest_health.recommended_stance}`} tone="blue" />
            {theses.latest_health.price_volatility_only && (
              <TierBadge label="Price Volatility Only" tone="neutral" />
            )}
            {theses.latest_health.thesis_intact_but_expensive && (
              <TierBadge label="Thesis Intact, Valuation Stretched" tone="caution" />
            )}
            {theses.latest_health.fundamental_deterioration_detected && (
              <TierBadge label="Fundamental Deterioration" tone="bear" />
            )}
          </div>
        </section>
      )}

      {!theses || theses.checkpoints.length === 0 ? (
        <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-6 text-center text-xs text-[var(--ink-secondary)]">
          No thesis checkpoints logged for {ticker} yet. Click{' '}
          <strong className="text-[var(--ink-primary)]">New Checkpoint</strong> to commit your first
          falsifiable investment thesis.
        </div>
      ) : (
        <div className="space-y-3">
          {theses.checkpoints.map((cp) => (
            <article
              key={cp.id}
              className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <TierBadge label={`v${cp.version}`} tone="blue" />
                  <TierBadge
                    label={cp.stance}
                    tone={cp.stance === 'Buy' ? 'bull' : cp.stance === 'Avoid' ? 'bear' : 'neutral'}
                  />
                  <span className="text-xs text-[var(--ink-muted)]">{humanizeToken(cp.horizon)}</span>
                </div>
                <span className="text-xs text-[var(--ink-muted)] tabular-nums">
                  {formatDate(cp.created_at)}
                </span>
              </div>
              {cp.conviction_notes && (
                <p className="mt-2 text-xs leading-relaxed text-[var(--ink-primary)]">
                  {cp.conviction_notes}
                </p>
              )}
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div>
                  <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                    Invalidation Triggers
                  </h4>
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[var(--ink-secondary)]">
                    {cp.invalidation_triggers.map((t) => (
                      <li key={t}>{t}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                    Tracked Catalysts
                  </h4>
                  <ul className="mt-1 space-y-1 text-xs text-[var(--ink-secondary)]">
                    {cp.catalysts.length === 0 ? (
                      <li>None logged</li>
                    ) : (
                      cp.catalysts.map((cat, idx) => (
                        <li key={idx} className="flex justify-between gap-2 tabular-nums">
                          <span>{String(cat.label ?? 'Catalyst')}</span>
                          <span className="font-semibold text-[var(--ink-primary)]">
                            {formatPercent(Number(cat.probability ?? 0), 0)}
                          </span>
                        </li>
                      ))
                    )}
                  </ul>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}