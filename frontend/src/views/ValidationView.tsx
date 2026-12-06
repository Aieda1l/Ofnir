import { AlertTriangle, FlaskConical, Play, RefreshCw, Target } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { TierBadge } from '../components/StatusBadge';
import { cn, formatDate, formatNumber, formatPercent, humanizeToken } from '../lib/format';
import type { CalibrationOverviewResponse, ValidationRunResponse } from '../lib/types';

interface ValidationViewProps {
  runResult: ValidationRunResponse | null;
  overview: CalibrationOverviewResponse | null;
  loading: boolean;
  error: string | null;
  onRunValidation: () => void;
  onRefreshOverview: () => void;
}

const STRATEGY_COLORS: Record<string, string> = {
  passive_index: 'var(--chart-neutral)',
  equal_weight: 'var(--chart-amber)',
  value_quality: 'var(--chart-violet)',
  qvm_multifactor: 'var(--chart-base)',
  qvm_with_risk_gate: 'var(--chart-bull)',
  full_ofnir: 'var(--chart-bear)',
};

export function ValidationView({
  runResult,
  overview,
  loading,
  error,
  onRunValidation,
  onRefreshOverview,
}: ValidationViewProps) {
  const report = runResult?.report ?? null;
  const strategyIds = report ? Object.keys(report.strategy_results) : [];

  const equityChartRows = (() => {
    if (!report || strategyIds.length === 0) return [];
    const baseCurve = report.strategy_results[strategyIds[0]]?.equity_curve ?? [];
    const step = Math.max(1, Math.floor(baseCurve.length / 40));
    const rows: Array<Record<string, string | number>> = [];
    for (let i = 0; i < baseCurve.length; i += step) {
      const date = baseCurve[i].trade_date;
      const point: Record<string, string | number> = { date: date.slice(5) };
      for (const sid of strategyIds) {
        const curve = report.strategy_results[sid]?.equity_curve;
        const pt = curve?.[i];
        if (pt) {
          point[sid] = Number((pt.cumulative_return * 100).toFixed(2));
        }
      }
      rows.push(point);
    }
    return rows;
  })();

  return (
    <div className="space-y-5" data-testid="validation-view">
      <header className="flex flex-col gap-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--ink-primary)]">
            Validation Laboratory &amp; Forecast Calibration
          </h1>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">
            Point-in-time walk-forward comparison across 6 competing strategies plus catalyst Brier-score calibration.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={loading}
            onClick={onRefreshOverview}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-3.5 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-hover)]"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} aria-hidden="true" />
            Refresh Ledger
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={onRunValidation}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)] hover:opacity-90 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
            {loading ? 'Running Walk-Forward…' : 'Run 6-Strategy Walk-Forward'}
          </button>
        </div>
      </header>

      {error && (
        <div role="alert" className="rounded-xl border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] p-4 text-xs text-[var(--semantic-bear)]">
          {error}
        </div>
      )}

      {report ? (
        <>
          {report.bias_disclosures.length > 0 && (
            <section className="min-w-0 rounded-xl border border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] p-4 text-xs">
              <h2 className="flex items-center gap-1.5 font-bold uppercase tracking-wider text-[var(--semantic-caution)]">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                Mandatory Methodological &amp; Bias Disclosures
              </h2>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-[var(--ink-primary)]">
                {report.bias_disclosures.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </section>
          )}

          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
                  Cumulative Net Return Comparison (%)
                </h2>
                <p className="text-xs text-[var(--ink-secondary)]">
                  Window: {formatDate(report.as_of_start)} → {formatDate(report.as_of_end)} · Universe:{' '}
                  {report.universe_tickers.join(', ')}
                </p>
              </div>
              <TierBadge label={`Top Sharpe: ${humanizeToken(report.leaderboard_by_sharpe[0])}`} tone="bull" />
            </div>
            <div className="mt-4 h-64 w-full min-w-0 overflow-hidden">
              <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                <LineChart data={equityChartRows} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                  <XAxis dataKey="date" tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }} />
                  <YAxis tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                  <RechartsTooltip
                    formatter={(val: unknown, name: unknown) => [`${Number(val).toFixed(2)}%`, humanizeToken(String(name))]}
                    contentStyle={{
                      backgroundColor: 'var(--surface-card)',
                      borderColor: 'var(--border-strong)',
                      color: 'var(--ink-primary)',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  {strategyIds.map((sid) => (
                    <Line
                      key={sid}
                      type="monotone"
                      dataKey={sid}
                      name={humanizeToken(sid)}
                      stroke={STRATEGY_COLORS[sid] ?? 'var(--chart-base)'}
                      strokeWidth={sid === 'full_ofnir' || sid === 'qvm_with_risk_gate' ? 2.5 : 1.5}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <h2 className="text-sm font-semibold text-[var(--ink-primary)]">Strategy Leaderboard</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[680px] border-collapse text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-[var(--border-hairline)] bg-[var(--surface-subtle)] text-[11px] uppercase text-[var(--ink-muted)]">
                    <th className="px-3 py-2 text-left">Strategy</th>
                    <th className="px-3 py-2 text-right">Total Return</th>
                    <th className="px-3 py-2 text-right">CAGR</th>
                    <th className="px-3 py-2 text-right">Sharpe</th>
                    <th className="px-3 py-2 text-right">Sortino</th>
                    <th className="px-3 py-2 text-right">Max DD</th>
                    <th className="px-3 py-2 text-right">Turnover</th>
                    <th className="px-3 py-2 text-right">Trades</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-hairline)]">
                  {report.leaderboard_by_sharpe.map((sid) => {
                    const m = report.strategy_results[sid]?.metrics;
                    if (!m) return null;
                    return (
                      <tr key={sid}>
                        <td className="px-3 py-2.5 font-sans font-semibold text-[var(--ink-primary)]">
                          {humanizeToken(sid)}
                        </td>
                        <td className="px-3 py-2.5 text-right">{formatPercent(m.total_return, 1, true)}</td>
                        <td className="px-3 py-2.5 text-right">{formatPercent(m.cagr, 1, true)}</td>
                        <td className="px-3 py-2.5 text-right font-semibold">{formatNumber(m.sharpe_ratio, 2)}</td>
                        <td className="px-3 py-2.5 text-right">{formatNumber(m.sortino_ratio, 2)}</td>
                        <td className="px-3 py-2.5 text-right text-[var(--semantic-bear)]">
                          {formatPercent(m.max_drawdown, 1)}
                        </td>
                        <td className="px-3 py-2.5 text-right">{formatPercent(m.turnover_ratio, 1)}</td>
                        <td className="px-3 py-2.5 text-right">{m.trade_count}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : (
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-8 text-center">
          <FlaskConical className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
          <h2 className="mt-3 text-base font-semibold text-[var(--ink-primary)]">
            Compare Competing Strategies Empirically
          </h2>
          <p className="mx-auto mt-1 max-w-lg text-sm text-[var(--ink-secondary)]">
            Run a strictly point-in-time walk-forward simulation comparing passive index, equal-weight,
            value+quality, QVM multifactor, QVM + Hard Risk Gate, and Full Ofnir strategies.
          </p>
        </section>
      )}

      {overview && (
        <div className="grid gap-4 lg:grid-cols-12">
          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-5">
            <h2 className="flex items-center gap-1.5 text-sm font-semibold text-[var(--ink-primary)]">
              <Target className="h-4 w-4 text-[var(--accent-blue)]" aria-hidden="true" />
              Catalyst Forecast Calibration (Brier Score)
            </h2>
            <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs tabular-nums">
              <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3">
                <span className="text-[var(--ink-muted)]">Resolved Samples</span>
                <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)]">
                  {overview.calibration.sample_count}
                </p>
              </div>
              <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3">
                <span className="text-[var(--ink-muted)]">Brier Score (lower is better)</span>
                <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)]">
                  {formatNumber(overview.calibration.brier_score, 3)}
                </p>
              </div>
            </div>
            {overview.calibration.buckets.length > 0 && (
              <ul className="mt-3 space-y-1.5 text-xs tabular-nums">
                {overview.calibration.buckets.map((b) => (
                  <li
                    key={b.bucket_label}
                    className="flex items-center justify-between rounded-md border border-[var(--border-hairline)] px-3 py-1.5"
                  >
                    <span className="font-medium text-[var(--ink-secondary)]">{b.bucket_label}</span>
                    <span>
                      Pred {formatPercent(b.mean_predicted_prob, 0)} vs. Obs{' '}
                      {formatPercent(b.observed_frequency, 0)} (n={b.count})
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-7">
            <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
              Persisted Experiment Ledger ({overview.experiments.length})
            </h2>
            {overview.experiments.length === 0 ? (
              <p className="mt-3 text-xs text-[var(--ink-secondary)]">
                No validation experiments persisted yet. Run a walk-forward simulation above to log versioned results.
              </p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full min-w-[460px] border-collapse text-xs tabular-nums">
                  <thead>
                    <tr className="border-b border-[var(--border-hairline)] text-[11px] uppercase text-[var(--ink-muted)]">
                      <th className="py-2 text-left">Strategy</th>
                      <th className="py-2 text-left">Window</th>
                      <th className="py-2 text-right">Sharpe</th>
                      <th className="py-2 text-right">Total Return</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {overview.experiments.slice(0, 10).map((exp) => (
                      <tr key={exp.experiment_id}>
                        <td className="py-2 font-sans font-medium text-[var(--ink-primary)]">
                          {humanizeToken(exp.strategy_id)}
                        </td>
                        <td className="py-2 text-[var(--ink-secondary)]">
                          {formatDate(exp.as_of_start)} → {formatDate(exp.as_of_end)}
                        </td>
                        <td className="py-2 text-right font-semibold">
                          {formatNumber(Number(exp.metrics.sharpe_ratio ?? NaN), 2)}
                        </td>
                        <td className="py-2 text-right">
                          {formatPercent(Number(exp.metrics.total_return ?? NaN), 1, true)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}