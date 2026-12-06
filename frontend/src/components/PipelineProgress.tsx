import { CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react';
import { cn } from '../lib/format';
import type { PipelineStageState } from '../lib/types';

export const INITIAL_PIPELINE_STAGES: PipelineStageState[] = [
  { stage: 'data_cache', label: 'Data Cache & SEC/Price/Macro Ingestion', status: 'pending' },
  { stage: 'deterministic_quant', label: 'Deterministic Fundamentals & Reverse-DCF', status: 'pending' },
  { stage: 'hard_risk_gate', label: 'Non-Overridable Hard Risk Gate', status: 'pending' },
  { stage: 'qualitative_agents', label: 'Specialists, Blind Bull/Bear & Claim Verifier', status: 'pending' },
];

export function PipelineProgress({
  ticker,
  stages,
}: {
  ticker: string;
  stages: PipelineStageState[];
}) {
  return (
    <section
      aria-label={`Analysis progress for ${ticker}`}
      aria-live="polite"
      className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Live Research Pipeline
          </p>
          <h2 className="mt-0.5 text-lg font-semibold text-[var(--ink-primary)]">
            Analyzing {ticker.toUpperCase()}…
          </h2>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-md border border-[var(--border-hairline)] bg-[var(--surface-subtle)] px-2.5 py-1 text-xs font-medium text-[var(--ink-secondary)]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          SSE Stream Active
        </span>
      </div>

      <ol className="mt-4 grid gap-2.5 md:grid-cols-2">
        {stages.map((st, idx) => (
          <li
            key={st.stage}
            className={cn(
              'flex items-start gap-3 rounded-lg border px-3.5 py-3',
              st.status === 'running'
                ? 'border-[var(--accent-blue)] bg-[var(--accent-blue-soft)]'
                : st.status === 'complete'
                  ? 'border-[var(--semantic-bull-border)] bg-[var(--semantic-bull-soft)]'
                  : st.status === 'error'
                    ? 'border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)]'
                    : 'border-[var(--border-hairline)] bg-[var(--surface-subtle)]',
            )}
          >
            <div className="mt-0.5 shrink-0">
              {st.status === 'complete' ? (
                <CheckCircle2 className="h-4 w-4 text-[var(--semantic-bull)]" aria-hidden="true" />
              ) : st.status === 'running' ? (
                <Loader2 className="h-4 w-4 animate-spin text-[var(--accent-blue)]" aria-hidden="true" />
              ) : st.status === 'error' ? (
                <XCircle className="h-4 w-4 text-[var(--semantic-bear)]" aria-hidden="true" />
              ) : (
                <Circle className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[var(--ink-primary)]">
                  {idx + 1}. {st.label}
                </span>
                {typeof st.elapsedMs === 'number' && (
                  <span className="text-[11px] text-[var(--ink-secondary)] tabular-nums">
                    {st.elapsedMs.toFixed(0)} ms
                  </span>
                )}
              </div>
              {st.meta && (
                <p className="mt-1 text-[11px] text-[var(--ink-secondary)] tabular-nums">{st.meta}</p>
              )}
            </div>
          </li>
        ))}
      </ol>

      <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6" aria-hidden="true">
        {Array.from({ length: 6 }).map((_, i) => (
          <div
            key={i}
            className="h-20 animate-pulse rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-subtle)]"
          />
        ))}
      </div>
    </section>
  );
}