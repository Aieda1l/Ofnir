import { ArrowUpRight, Compass, Filter, Play, RefreshCw, ShieldAlert, Sparkles, TrendingDown } from 'lucide-react';
import { useMemo, useState } from 'react';
import { RiskGatePill, TierBadge } from '../components/StatusBadge';
import {
  cn,
  formatCurrency,
  formatNumber,
  formatPercent,
  humanizeToken,
} from '../lib/format';
import type { DiscoveryRunResult, RankedOpportunity } from '../lib/types';

interface DiscoveryViewProps {
  data: DiscoveryRunResult | null;
  loading: boolean;
  error: string | null;
  onRunDiscovery: (forceRefresh?: boolean) => void;
  onOpenTicker: (ticker: string, forceAnalyze?: boolean) => void;
}

export function DiscoveryView({
  data,
  loading,
  error,
  onRunDiscovery,
  onOpenTicker,
}: DiscoveryViewProps) {
  const [horizon, setHorizon] = useState<'long_term' | 'medium_term'>('long_term');
  const [onlyEligible, setOnlyEligible] = useState(false);
  const [archetypeFilter, setArchetypeFilter] = useState<string>('all');

  const rows = useMemo<RankedOpportunity[]>(() => {
    if (!data) return [];
    const filtered = data.opportunities.filter((item) => {
      if (onlyEligible && !item.eligibility.eligible) return false;
      if (archetypeFilter !== 'all' && !item.archetypes.tags.includes(archetypeFilter)) {
        return false;
      }
      return true;
    });
    return [...filtered].sort((a, b) => {
      const rankA = horizon === 'long_term' ? a.long_term_rank : a.medium_term_rank;
      const rankB = horizon === 'long_term' ? b.long_term_rank : b.medium_term_rank;
      if (rankA !== null && rankB !== null) return rankA - rankB;
      if (rankA !== null) return -1;
      if (rankB !== null) return 1;
      return b.research_priority_score - a.research_priority_score;
    });
  }, [data, horizon, onlyEligible, archetypeFilter]);

  if (loading && !data) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-24 animate-pulse rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
        <div className="h-72 animate-pulse rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] p-5"
      >
        <h2 className="text-sm font-bold text-[var(--semantic-bear)]">Discovery Screen Failed</h2>
        <p className="mt-1 text-sm text-[var(--ink-primary)]">{error}</p>
        <button
          type="button"
          onClick={() => onRunDiscovery(false)}
          className="mt-3 inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry Screen
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-8 text-center">
        <Compass className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
        <h2 className="mt-3 text-base font-semibold text-[var(--ink-primary)]">
          Systematic Opportunity Discovery
        </h2>
        <p className="mx-auto mt-1 max-w-md text-sm text-[var(--ink-secondary)]">
          Screen the eligible equity universe deterministically across quality, valuation, momentum,
          and capital allocation before committing AI research resources.
        </p>
        <button
          type="button"
          onClick={() => onRunDiscovery(false)}
          className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          <Play className="h-4 w-4" aria-hidden="true" />
          Run Deterministic Screen
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5" data-testid="discovery-view">
      <header className="flex flex-col gap-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight text-[var(--ink-primary)]">
              Opportunity Discovery &amp; Screener
            </h1>
            <TierBadge label={`Model ${data.model_version}`} tone="blue" />
            {data.is_provisional && <TierBadge label="Provisional Weights" tone="caution" />}
          </div>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">
            Deterministic sector-relative + universe ranking with Hard Risk Gate enforcement.{' '}
            {data.provisional_disclaimer}
          </p>
        </div>
        <button
          type="button"
          disabled={loading}
          onClick={() => onRunDiscovery(false)}
          className="inline-flex min-h-[44px] shrink-0 items-center justify-center gap-2 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-4 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-hover)] disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} aria-hidden="true" />
          {loading ? 'Screening…' : 'Refresh Screen'}
        </button>
      </header>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
            Universe / Eligible
          </p>
          <p className="mt-1.5 text-2xl font-semibold text-[var(--ink-primary)] tabular-nums">
            {data.eligible_count} / {data.universe_size}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
            {data.vetoed_count} Risk Vetoed
          </p>
        </div>
        <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <p className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--semantic-bull)]">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Undervalued Compounders
          </p>
          <p className="mt-1.5 text-sm font-semibold text-[var(--ink-primary)] tabular-nums">
            {data.undervalued_compounders.length > 0
              ? data.undervalued_compounders.join(', ')
              : 'None detected'}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">High ROIC + discount to base value</p>
        </div>
        <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <p className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--semantic-caution)]">
            <TrendingDown className="h-3.5 w-3.5" aria-hidden="true" />
            Value Traps / Deteriorating
          </p>
          <p className="mt-1.5 text-sm font-semibold text-[var(--ink-primary)] tabular-nums">
            {[...new Set([...data.potential_value_traps, ...data.quality_deteriorations])].join(
              ', ',
            ) || 'None detected'}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">Flagged before AI spend</p>
        </div>
        <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <p className="inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-blue)]">
            <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
            Top Research Queue
          </p>
          <p className="mt-1.5 text-sm font-semibold text-[var(--ink-primary)] tabular-nums">
            {data.research_queue.slice(0, 4).join(' → ') || 'Empty'}
          </p>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">Prioritized by expected utility</p>
        </div>
      </div>

      <section className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]">
        <div className="flex flex-col gap-3 border-b border-[var(--border-hairline)] p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="inline-flex rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] p-1">
            <button
              type="button"
              onClick={() => setHorizon('long_term')}
              className={cn(
                'min-h-[38px] rounded-md px-3 text-xs font-semibold transition-colors',
                horizon === 'long_term'
                  ? 'bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs'
                  : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]',
              )}
            >
              Long-Term (1–10y)
            </button>
            <button
              type="button"
              onClick={() => setHorizon('medium_term')}
              className={cn(
                'min-h-[38px] rounded-md px-3 text-xs font-semibold transition-colors',
                horizon === 'medium_term'
                  ? 'bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs'
                  : 'text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]',
              )}
            >
              Medium-Term (3–12m)
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label className="inline-flex min-h-[38px] items-center gap-2 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] px-3 text-xs font-medium text-[var(--ink-primary)]">
              <input
                type="checkbox"
                checked={onlyEligible}
                onChange={(e) => setOnlyEligible(e.target.checked)}
                className="h-4 w-4 rounded accent-[var(--accent-blue)]"
              />
              Eligible Only
            </label>
            <div className="inline-flex items-center gap-1.5">
              <Filter className="h-3.5 w-3.5 text-[var(--ink-muted)]" aria-hidden="true" />
              <label htmlFor="archetype-filter" className="sr-only">
                Filter by archetype
              </label>
              <select
                id="archetype-filter"
                value={archetypeFilter}
                onChange={(e) => setArchetypeFilter(e.target.value)}
                className="min-h-[38px] rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2.5 text-xs text-[var(--ink-primary)]"
              >
                <option value="all">All Archetypes</option>
                <option value="undervalued_compounder">Undervalued Compounder</option>
                <option value="high_quality_expensive">High Quality / Expensive</option>
                <option value="potential_value_trap">Potential Value Trap</option>
                <option value="quality_deterioration">Quality Deterioration</option>
                <option value="catalyst_insider_cluster">Insider Buy Cluster</option>
              </select>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-hairline)] bg-[var(--surface-subtle)] text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                <th className="px-4 py-3">Rank</th>
                <th className="px-4 py-3">Security</th>
                <th className="px-4 py-3 text-right">Price</th>
                <th className="px-4 py-3 text-right">Base Value</th>
                <th className="px-4 py-3 text-right">MoS</th>
                <th className="px-4 py-3 text-right">Score</th>
                <th className="px-4 py-3">Risk Gate</th>
                <th className="px-4 py-3">Archetypes &amp; Tiers</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              {rows.map((item) => {
                const rank = horizon === 'long_term' ? item.long_term_rank : item.medium_term_rank;
                const score =
                  horizon === 'long_term' ? item.long_term_score : item.medium_term_score;
                const mos = item.margin_of_safety_base;
                return (
                  <tr
                    key={item.ticker}
                    className="transition-colors hover:bg-[var(--surface-subtle)]/70"
                  >
                    <td className="px-4 py-3 font-semibold text-[var(--ink-primary)] tabular-nums">
                      {rank !== null ? `#${rank}` : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-mono text-sm font-semibold text-[var(--ink-primary)]">
                        {item.ticker}
                      </div>
                      <div className="text-[11px] text-[var(--ink-secondary)]">
                        {item.company_name} · {item.sector}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-[var(--ink-primary)] tabular-nums">
                      {formatCurrency(item.current_price)}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-[var(--ink-primary)] tabular-nums">
                      {formatCurrency(item.fair_value_base)}
                    </td>
                    <td
                      className={cn(
                        'px-4 py-3 text-right font-semibold tabular-nums',
                        mos !== null && mos >= 0.1
                          ? 'text-[var(--semantic-bull)]'
                          : mos !== null && mos <= -0.1
                            ? 'text-[var(--semantic-bear)]'
                            : 'text-[var(--ink-secondary)]',
                      )}
                    >
                      {formatPercent(mos, 1, true)}
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-[var(--ink-primary)] tabular-nums">
                      {score !== null ? formatNumber(score, 1) : 'Excl.'}
                    </td>
                    <td className="px-4 py-3">
                      <RiskGatePill status={item.risk_gate_status} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        <TierBadge label={humanizeToken(item.business_quality_tier)} />
                        {item.archetypes.tags.slice(0, 2).map((tag) => (
                          <TierBadge
                            key={tag}
                            label={humanizeToken(tag)}
                            tone={
                              tag.includes('compounder') || tag.includes('catalyst')
                                ? 'bull'
                                : tag.includes('trap') || tag.includes('veto') || tag.includes('deterioration')
                                  ? 'bear'
                                  : 'caution'
                            }
                          />
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenTicker(item.ticker, true)}
                        className="inline-flex min-h-[38px] items-center gap-1 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-card)] px-3 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-hover)]"
                      >
                        Research
                        <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}