import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { TierBadge } from '../../components/StatusBadge';
import {
  cn,
  formatCompactCurrency,
  formatCurrency,
  formatDate,
  formatMultiple,
  formatPercent,
  humanizeToken,
} from '../../lib/format';
import type { DossierPayload, ValuationReport } from '../../lib/types';

interface SynthesisTabProps {
  dossier: DossierPayload;
  liveValuation: ValuationReport;
  selectedHorizon: '12m' | '3y' | '5y';
  onSelectHorizon: (h: '12m' | '3y' | '5y') => void;
  onOpenEvidence: (cacheRecordId: string, query?: string) => void;
}

export function SynthesisTab({
  dossier,
  liveValuation,
  selectedHorizon,
  onSelectHorizon,
  onOpenEvidence,
}: SynthesisTabProps) {
  const { quant, qualitative } = dossier;
  const activeScenario =
    liveValuation.scenarios.find((s) => s.horizon === selectedHorizon) ??
    liveValuation.scenarios[0];

  const scenarioChartData = activeScenario
    ? [
        {
          case: `Bear (${Math.round(activeScenario.bear_prob * 100)}%)`,
          price: activeScenario.bear_price ?? 0,
          fill: 'var(--chart-bear)',
        },
        {
          case: 'Current',
          price: liveValuation.current_price ?? 0,
          fill: 'var(--chart-neutral)',
        },
        {
          case: `Base (${Math.round(activeScenario.base_prob * 100)}%)`,
          price: activeScenario.base_price ?? 0,
          fill: 'var(--chart-base)',
        },
        {
          case: `Bull (${Math.round(activeScenario.bull_prob * 100)}%)`,
          price: activeScenario.bull_price ?? 0,
          fill: 'var(--chart-bull)',
        },
      ]
    : [];

  const summaryRows: Array<[string, string, string]> = [
    ['Revenue', formatCompactCurrency(quant.revenue), `3Y CAGR ${formatPercent(quant.revenue_cagr_3y, 1, true)}`],
    ['Operating Income', formatCompactCurrency(quant.operating_income), `Margin ${formatPercent(quant.operating_margin, 1)}`],
    ['Free Cash Flow', formatCompactCurrency(quant.free_cash_flow), `Margin ${formatPercent(quant.fcf_margin, 1)}`],
    ['EV / EBIT', formatMultiple(quant.ev_to_ebit, 1), `P/E ${formatMultiple(quant.pe_ratio, 1)}`],
    ['Share Dilution (3Y)', formatPercent(quant.share_dilution_3y_cagr, 1, true), `SBC/Rev ${formatPercent(quant.sbc_to_revenue, 1)}`],
    ['12-1M Momentum', formatPercent(quant.momentum.momentum_12_1m, 1, true), `Vol ${formatPercent(quant.momentum.annualized_volatility, 1)}`],
    ['Monte Carlo P50', formatCurrency(liveValuation.monte_carlo.p50_price), `P(>Current) ${formatPercent(liveValuation.monte_carlo.prob_above_current_price, 0)}`],
  ];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
                Probability-Weighted Scenario Targets
              </h2>
              <p className="text-xs text-[var(--ink-secondary)]">
                Method: {humanizeToken(liveValuation.primary_methodology)} · Uncertainty:{' '}
                {humanizeToken(liveValuation.uncertainty_band)}
              </p>
            </div>
            <div className="inline-flex rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] p-0.5">
              {(['12m', '3y', '5y'] as const).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => onSelectHorizon(h)}
                  className={cn(
                    'min-h-[34px] rounded-md px-2.5 text-xs font-semibold uppercase',
                    selectedHorizon === h
                      ? 'bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-xs'
                      : 'text-[var(--ink-secondary)]',
                  )}
                >
                  {h}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 h-60 w-full min-w-0 overflow-hidden">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <BarChart data={scenarioChartData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="case" tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }} />
                <YAxis
                  tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }}
                  domain={[0, (dataMax: number) => Math.ceil((dataMax || 100) * 1.15)]}
                  tickFormatter={(v) => `$${v}`}
                />
                <RechartsTooltip
                  formatter={(val: unknown) => [formatCurrency(Number(val)), 'Target Price']}
                  contentStyle={{
                    backgroundColor: 'var(--surface-card)',
                    borderColor: 'var(--border-strong)',
                    color: 'var(--ink-primary)',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="price" radius={[6, 6, 0, 0]} isAnimationActive={false}>
                  {scenarioChartData.map((entry) => (
                    <Cell key={entry.case} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          {activeScenario && (
            <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs tabular-nums">
              <div>
                <span className="block text-[11px] text-[var(--ink-muted)]">Expected Price</span>
                <span className="font-semibold text-[var(--ink-primary)]">
                  {formatCurrency(activeScenario.expected_price)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] text-[var(--ink-muted)]">Expected Return</span>
                <span className="font-semibold text-[var(--ink-primary)]">
                  {formatPercent(activeScenario.expected_total_return, 1, true)}
                </span>
              </div>
              <div>
                <span className="block text-[11px] text-[var(--ink-muted)]">Expected CAGR</span>
                <span className="font-semibold text-[var(--ink-primary)]">
                  {formatPercent(activeScenario.expected_cagr, 1, true)}
                </span>
              </div>
            </div>
          )}
        </section>

        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-5">
          <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
            Deterministic Fundamentals Snapshot
          </h2>
          <p className="text-xs text-[var(--ink-secondary)]">
            Basis: {quant.reporting_basis} · Period End {formatDate(quant.latest_period_end)}
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {summaryRows.map(([label, val, sub]) => (
                  <tr key={label}>
                    <td className="py-2 font-medium text-[var(--ink-secondary)]">{label}</td>
                    <td className="py-2 text-right font-semibold text-[var(--ink-primary)] tabular-nums">
                      {val}
                    </td>
                    <td className="py-2 text-right text-[11px] text-[var(--ink-muted)] tabular-nums">
                      {sub}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
            Data Provenance &amp; Cache Freshness
          </h2>
          <span className="text-xs text-[var(--ink-secondary)] tabular-nums">
            {qualitative.verification.verified_count}/{qualitative.verification.total_claims} claims verified ·{' '}
            {qualitative.verification.mismatch_count} numeric mismatches
          </span>
        </div>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {dossier.freshness.map((f) => (
            <button
              key={`${f.provider}-${f.record_type}-${f.cache_record_id}`}
              type="button"
              onClick={() => onOpenEvidence(f.cache_record_id)}
              className="flex flex-col rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-left transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--surface-hover)]"
            >
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-semibold uppercase text-[var(--ink-primary)]">{f.provider}</span>
                <TierBadge label={f.cache_hit ? 'Cache Hit' : 'Fresh'} tone={f.cache_hit ? 'neutral' : 'bull'} />
              </div>
              <span className="mt-1 text-[11px] text-[var(--ink-secondary)]">{f.record_type}</span>
              <span className="mt-1 text-[11px] text-[var(--ink-muted)] tabular-nums">
                As-of {formatDate(f.as_of_date)}
              </span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}