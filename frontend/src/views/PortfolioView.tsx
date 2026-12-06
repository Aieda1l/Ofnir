import { AlertTriangle, Briefcase, Plus, RefreshCw, ShieldAlert, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { RiskGatePill, TierBadge } from '../components/StatusBadge';
import {
  cn,
  formatCompactCurrency,
  formatCurrency,
  formatNumber,
  formatPercent,
  humanizeToken,
} from '../lib/format';
import type { BusinessModelType, PortfolioResponse } from '../lib/types';

interface PortfolioViewProps {
  data: PortfolioResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: (cashUsd?: number) => void;
  onAddHolding: (payload: {
    ticker: string;
    shares: number;
    avg_cost: number;
    sector: string;
    business_model: BusinessModelType;
  }) => Promise<void>;
  onRemoveHolding: (ticker: string) => Promise<void>;
  onOpenTicker: (ticker: string) => void;
}

export function PortfolioView({
  data,
  loading,
  error,
  onRefresh,
  onAddHolding,
  onRemoveHolding,
  onOpenTicker,
}: PortfolioViewProps) {
  const [ticker, setTicker] = useState('ACME');
  const [shares, setShares] = useState('100');
  const [avgCost, setAvgCost] = useState('140');
  const [sector, setSector] = useState('Industrials');
  const [businessModel, setBusinessModel] = useState<BusinessModelType>('operating');
  const [cashUsd, setCashUsd] = useState('25000');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleanTicker = ticker.trim().toUpperCase();
    const parsedShares = Number(shares);
    const parsedCost = Number(avgCost);
    if (!cleanTicker || !Number.isFinite(parsedShares) || parsedShares <= 0 || !Number.isFinite(parsedCost) || parsedCost <= 0) {
      setFormError('Enter a valid ticker, positive shares, and positive average cost.');
      return;
    }
    setFormError(null);
    setSubmitting(true);
    try {
      await onAddHolding({
        ticker: cleanTicker,
        shares: parsedShares,
        avg_cost: parsedCost,
        sector: sector.trim() || 'Unclassified',
        business_model: businessModel,
      });
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save holding.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !data) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-24 animate-pulse rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
        <div className="h-64 animate-pulse rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]" />
      </div>
    );
  }

  if (error && !data) {
    return (
      <div role="alert" className="rounded-xl border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] p-5">
        <h2 className="text-sm font-bold text-[var(--semantic-bear)]">Portfolio Evaluation Failed</h2>
        <p className="mt-1 text-sm text-[var(--ink-primary)]">{error}</p>
        <button
          type="button"
          onClick={() => onRefresh()}
          className="mt-3 inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </button>
      </div>
    );
  }

  const report = data?.report;

  return (
    <div className="space-y-5" data-testid="portfolio-view">
      <header className="flex flex-col gap-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 sm:flex-row sm:items-center sm:justify-between sm:p-5">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[var(--ink-primary)]">
            Portfolio Intelligence &amp; Risk Controls
          </h1>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">
            Constant-correlation shrunk covariance, concentration caps, stress scenarios, and tax-aware rebalancing.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="portfolio-cash" className="text-xs font-medium text-[var(--ink-secondary)]">
            Cash ($)
          </label>
          <input
            id="portfolio-cash"
            type="number"
            min={0}
            step={1000}
            value={cashUsd}
            onChange={(e) => setCashUsd(e.target.value)}
            className="min-h-[42px] w-28 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2.5 text-xs tabular-nums"
          />
          <button
            type="button"
            disabled={loading}
            onClick={() => onRefresh(Number(cashUsd) || 0)}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-3.5 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-hover)]"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} aria-hidden="true" />
            Evaluate
          </button>
        </div>
      </header>

      {report && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">Total Value</p>
            <p className="mt-1.5 text-xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatCompactCurrency(report.total_value_usd)}
            </p>
            <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              Cash {formatPercent(report.cash_weight, 1)}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">Ann. Volatility</p>
            <p className="mt-1.5 text-xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatPercent(report.covariance.portfolio_annualized_volatility, 1)}
            </p>
            <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              Avg Corr {formatNumber(report.covariance.average_pairwise_correlation, 2)}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">Portfolio Beta</p>
            <p className="mt-1.5 text-xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatNumber(report.portfolio_beta, 2)}
            </p>
            <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              Eff. N {formatNumber(report.covariance.effective_n_positions, 1)}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">Hist. Max Drawdown</p>
            <p className="mt-1.5 text-xl font-semibold text-[var(--semantic-bear)] tabular-nums">
              {formatPercent(report.historical_max_drawdown, 1)}
            </p>
            <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              ES-95 Daily {formatPercent(report.expected_shortfall_95_daily, 2)}
            </p>
          </div>
          <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">Diversification</p>
            <p className="mt-1.5 text-xl font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatNumber(report.covariance.diversification_ratio, 2)}
            </p>
            <p className="mt-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              {report.positions.length} active positions
            </p>
          </div>
        </div>
      )}

      {report && report.concentration_alerts.length > 0 && (
        <div className="rounded-xl border border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] p-4 text-xs">
          <p className="flex items-center gap-1.5 font-semibold text-[var(--semantic-caution)]">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            Concentration Guardrail Alerts
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[var(--ink-primary)]">
            {report.concentration_alerts.map((alert) => (
              <li key={alert}>{alert}</li>
            ))}
          </ul>
        </div>
      )}

      <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
        <h2 className="text-sm font-semibold text-[var(--ink-primary)]">Add / Update Holding</h2>
        <form onSubmit={handleAdd} className="mt-3 grid items-end gap-2.5 sm:grid-cols-6">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">Ticker</span>
            <input
              type="text"
              aria-label="Holding ticker"
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
              placeholder="e.g. ACME"
              className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 font-mono text-xs uppercase"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">Shares</span>
            <input
              type="number"
              step="0.01"
              aria-label="Holding shares"
              value={shares}
              onChange={(e) => setShares(e.target.value)}
              placeholder="100"
              className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-xs tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">Avg Cost ($)</span>
            <input
              type="number"
              step="0.01"
              aria-label="Average cost"
              value={avgCost}
              onChange={(e) => setAvgCost(e.target.value)}
              placeholder="140.00"
              className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-xs tabular-nums"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">Sector</span>
            <input
              type="text"
              aria-label="Sector"
              value={sector}
              onChange={(e) => setSector(e.target.value)}
              placeholder="Industrials"
              className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-xs"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium text-[var(--ink-muted)]">Model</span>
            <select
              aria-label="Business model"
              value={businessModel}
              onChange={(e) => setBusinessModel(e.target.value as BusinessModelType)}
              className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2.5 text-xs"
            >
              <option value="operating">Operating</option>
              <option value="software">Software</option>
              <option value="bank">Bank</option>
              <option value="reit">REIT</option>
              <option value="distressed">Distressed</option>
            </select>
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex min-h-[42px] items-center justify-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-3 text-xs font-semibold text-[var(--accent-primary-ink)] hover:opacity-90 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Save Position
          </button>
        </form>
        {formError && <p role="alert" className="mt-2 text-xs text-[var(--semantic-bear)]">{formError}</p>}
      </section>

      {report && (
        <div className="grid gap-4 lg:grid-cols-12">
          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-7">
            <h2 className="text-sm font-semibold text-[var(--ink-primary)]">Current Positions</h2>
            {report.positions.length === 0 ? (
              <div className="mt-4 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-6 text-center text-xs text-[var(--ink-secondary)]">
                <Briefcase className="mx-auto h-6 w-6 text-[var(--ink-muted)]" aria-hidden="true" />
                <p className="mt-2">No holdings logged yet. Add a position above to compute risk attribution.</p>
              </div>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full min-w-[520px] border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-[var(--border-hairline)] text-[11px] uppercase text-[var(--ink-muted)]">
                      <th className="py-2 text-left">Ticker</th>
                      <th className="py-2 text-right">Shares</th>
                      <th className="py-2 text-right">Price</th>
                      <th className="py-2 text-right">Weight</th>
                      <th className="py-2 text-right">Unrealized P&amp;L</th>
                      <th className="py-2 text-right">Remove</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)] tabular-nums">
                    {report.positions.map((pos) => (
                      <tr key={pos.ticker}>
                        <td className="py-2.5">
                          <button
                            type="button"
                            onClick={() => onOpenTicker(pos.ticker)}
                            className="font-mono font-semibold text-[var(--accent-blue)] hover:underline"
                          >
                            {pos.ticker}
                          </button>
                          <span className="ml-1.5 text-[11px] text-[var(--ink-muted)]">{pos.sector}</span>
                        </td>
                        <td className="py-2.5 text-right">{formatNumber(pos.shares, 1)}</td>
                        <td className="py-2.5 text-right">{formatCurrency(pos.current_price)}</td>
                        <td className="py-2.5 text-right font-semibold">{formatPercent(pos.weight, 1)}</td>
                        <td
                          className={cn(
                            'py-2.5 text-right font-semibold',
                            pos.unrealized_pnl_usd >= 0
                              ? 'text-[var(--semantic-bull)]'
                              : 'text-[var(--semantic-bear)]',
                          )}
                        >
                          {formatCompactCurrency(pos.unrealized_pnl_usd)} ({formatPercent(pos.unrealized_return, 1, true)})
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            type="button"
                            aria-label={`Remove ${pos.ticker}`}
                            onClick={() => void onRemoveHolding(pos.ticker)}
                            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[var(--border-hairline)] text-[var(--ink-muted)] hover:text-[var(--semantic-bear)]"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-5">
            <h2 className="text-sm font-semibold text-[var(--ink-primary)]">Macro &amp; Drawdown Stress Tests</h2>
            <div className="mt-3 space-y-2">
              {report.stress_tests.map((st) => (
                <div
                  key={st.scenario_id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] px-3 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <p className="font-semibold text-[var(--ink-primary)]">{st.name}</p>
                    <p className="text-[11px] text-[var(--ink-muted)] tabular-nums">
                      Market {formatPercent(st.market_shock, 0)} · Rates {st.rate_shock_bps >= 0 ? `+${st.rate_shock_bps}` : st.rate_shock_bps} bps
                    </p>
                  </div>
                  <div className="shrink-0 text-right tabular-nums">
                    <p className="font-semibold text-[var(--semantic-bear)]">
                      {formatPercent(st.estimated_portfolio_return, 1, true)}
                    </p>
                    <p className="text-[11px] text-[var(--ink-secondary)]">
                      {formatCompactCurrency(st.estimated_pnl_usd)}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}

      {report && report.decisions.length > 0 && (
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <h2 className="flex items-center gap-1.5 text-sm font-semibold text-[var(--ink-primary)]">
            <ShieldAlert className="h-4 w-4 text-[var(--accent-blue)]" aria-hidden="true" />
            Portfolio-Aware Decisions (Tax &amp; Opportunity Cost Adjusted)
          </h2>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[680px] border-collapse text-xs">
              <thead>
                <tr className="border-b border-[var(--border-hairline)] text-[11px] uppercase text-[var(--ink-muted)]">
                  <th className="py-2 text-left">Ticker</th>
                  <th className="py-2 text-left">Action</th>
                  <th className="py-2 text-left">Risk Gate</th>
                  <th className="py-2 text-right">Current → Target</th>
                  <th className="py-2 text-right">Exp. CAGR</th>
                  <th className="py-2 text-left pl-4">Rationale</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {report.decisions.map((dec) => (
                  <tr key={dec.ticker}>
                    <td className="py-2.5 font-mono font-semibold text-[var(--ink-primary)]">{dec.ticker}</td>
                    <td className="py-2.5">
                      <TierBadge
                        label={humanizeToken(dec.action)}
                        tone={
                          dec.action === 'Buy'
                            ? 'bull'
                            : dec.action === 'Exit' || dec.action === 'Reduce'
                              ? 'bear'
                              : 'neutral'
                        }
                      />
                    </td>
                    <td className="py-2.5">
                      <RiskGatePill status={dec.risk_gate_status} />
                    </td>
                    <td className="py-2.5 text-right tabular-nums">
                      {formatPercent(dec.current_weight, 1)} → {formatPercent(dec.target_weight, 1)}
                    </td>
                    <td className="py-2.5 text-right tabular-nums">
                      {formatPercent(dec.expected_annual_return, 1, true)}
                    </td>
                    <td className="py-2.5 pl-4 text-[var(--ink-secondary)]">{dec.rationale}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}