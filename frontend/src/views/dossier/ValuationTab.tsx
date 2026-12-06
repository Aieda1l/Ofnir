import * as Slider from '@radix-ui/react-slider';
import * as Switch from '@radix-ui/react-switch';
import { RotateCcw, Sliders } from 'lucide-react';
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  cn,
  formatCurrency,
  formatMultiple,
  formatPercent,
} from '../../lib/format';
import type { DossierPayload, ValuationAssumptions, ValuationReport } from '../../lib/types';

interface ValuationTabProps {
  dossier: DossierPayload;
  liveValuation: ValuationReport;
  assumptions: ValuationAssumptions;
  recalcMs: number | null;
  recalcBusy: boolean;
  onUpdateAssumptions: (next: ValuationAssumptions) => void;
}

export function ValuationTab({
  dossier,
  liveValuation,
  assumptions,
  recalcMs,
  recalcBusy,
  onUpdateAssumptions,
}: ValuationTabProps) {
  const historicalChartData = [...dossier.quant.yearly_history]
    .sort((a, b) => a.fiscal_year - b.fiscal_year)
    .map((row) => ({
      year: `FY${String(row.fiscal_year).slice(-2)}`,
      revenueB: row.revenue !== null ? Number((row.revenue / 1e9).toFixed(2)) : null,
      fcfB: row.free_cash_flow !== null ? Number((row.free_cash_flow / 1e9).toFixed(2)) : null,
      roicPct: row.roic !== null ? Number((row.roic * 100).toFixed(1)) : null,
    }));

  const sensitivityGrid = liveValuation.reverse_dcf.sensitivity_grid ?? [];
  const uniqueRates = [...new Set(sensitivityGrid.map((c) => c.discount_rate))].sort((a, b) => a - b);
  const uniqueMultiples = [...new Set(sensitivityGrid.map((c) => c.terminal_multiple))].sort(
    (a, b) => a - b,
  );

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-5">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[var(--accent-blue)]" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
                Interactive Reverse-DCF Controls
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onUpdateAssumptions(dossier.valuation.assumptions)}
              className="inline-flex min-h-[34px] items-center gap-1 rounded-md border border-[var(--border-strong)] px-2 text-xs font-medium text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
            >
              <RotateCcw className="h-3 w-3" aria-hidden="true" />
              Reset
            </button>
          </div>
          <p className="mt-1 text-xs text-[var(--ink-secondary)]">
            Recalculates deterministically via FastAPI without re-running LLMs.
            {recalcMs !== null && (
              <span className="ml-1 font-semibold text-[var(--semantic-bull)] tabular-nums">
                ({recalcMs.toFixed(1)} ms)
              </span>
            )}
          </p>

          <div className="mt-4 space-y-5">
            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[var(--ink-secondary)]">Discount Rate (WACC)</span>
                <span className="font-semibold text-[var(--ink-primary)] tabular-nums">
                  {formatPercent(assumptions.discount_rate, 1)}
                </span>
              </div>
              <Slider.Root
                aria-label="Discount rate"
                min={0.06}
                max={0.16}
                step={0.005}
                value={[assumptions.discount_rate]}
                onValueChange={([v]) => onUpdateAssumptions({ ...assumptions, discount_rate: v })}
                className="relative mt-2 flex h-5 w-full touch-none items-center select-none"
              >
                <Slider.Track className="relative h-1.5 grow rounded-full bg-[var(--border-strong)]">
                  <Slider.Range className="absolute h-full rounded-full bg-[var(--accent-blue)]" />
                </Slider.Track>
                <Slider.Thumb className="block h-4 w-4 rounded-full border-2 border-[var(--accent-blue)] bg-[var(--surface-card)] shadow" />
              </Slider.Root>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[var(--ink-secondary)]">Terminal FCF Multiple</span>
                <span className="font-semibold text-[var(--ink-primary)] tabular-nums">
                  {formatMultiple(assumptions.terminal_multiple, 1)}
                </span>
              </div>
              <Slider.Root
                aria-label="Terminal FCF multiple"
                min={8}
                max={28}
                step={1}
                value={[assumptions.terminal_multiple]}
                onValueChange={([v]) => onUpdateAssumptions({ ...assumptions, terminal_multiple: v })}
                className="relative mt-2 flex h-5 w-full touch-none items-center select-none"
              >
                <Slider.Track className="relative h-1.5 grow rounded-full bg-[var(--border-strong)]">
                  <Slider.Range className="absolute h-full rounded-full bg-[var(--accent-blue)]" />
                </Slider.Track>
                <Slider.Thumb className="block h-4 w-4 rounded-full border-2 border-[var(--accent-blue)] bg-[var(--surface-card)] shadow" />
              </Slider.Root>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-[var(--ink-secondary)]">Terminal Growth Rate</span>
                <span className="font-semibold text-[var(--ink-primary)] tabular-nums">
                  {formatPercent(assumptions.terminal_growth_rate, 1)}
                </span>
              </div>
              <Slider.Root
                aria-label="Terminal growth rate"
                min={0.01}
                max={0.045}
                step={0.005}
                value={[assumptions.terminal_growth_rate]}
                onValueChange={([v]) => onUpdateAssumptions({ ...assumptions, terminal_growth_rate: v })}
                className="relative mt-2 flex h-5 w-full touch-none items-center select-none"
              >
                <Slider.Track className="relative h-1.5 grow rounded-full bg-[var(--border-strong)]">
                  <Slider.Range className="absolute h-full rounded-full bg-[var(--accent-blue)]" />
                </Slider.Track>
                <Slider.Thumb className="block h-4 w-4 rounded-full border-2 border-[var(--accent-blue)] bg-[var(--surface-card)] shadow" />
              </Slider.Root>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] px-3 py-2.5">
              <div>
                <span className="block text-xs font-semibold text-[var(--ink-primary)]">
                  Deduct Stock-Based Compensation
                </span>
                <span className="text-[11px] text-[var(--ink-secondary)]">
                  Treat SBC as a real economic cash expense
                </span>
              </div>
              <Switch.Root
                aria-label="Deduct stock-based compensation"
                checked={assumptions.use_sbc_adjusted_fcf}
                onCheckedChange={(checked) =>
                  onUpdateAssumptions({ ...assumptions, use_sbc_adjusted_fcf: checked })
                }
                className="relative h-6 w-11 rounded-full border border-[var(--border-strong)] bg-[var(--surface-canvas)] data-[state=checked]:bg-[var(--accent-blue)]"
              >
                <Switch.Thumb className="block h-4 w-4 translate-x-1 rounded-full bg-[var(--ink-primary)] transition-transform data-[state=checked]:translate-x-5 data-[state=checked]:bg-white" />
              </Switch.Root>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-2.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs tabular-nums">
            <div>
              <span className="block text-[11px] text-[var(--ink-muted)]">
                Base Fair Value {recalcBusy ? '(updating…)' : ''}
              </span>
              <span className="text-base font-semibold text-[var(--ink-primary)]">
                {formatCurrency(liveValuation.fair_value_base)}
              </span>
            </div>
            <div>
              <span className="block text-[11px] text-[var(--ink-muted)]">Implied 5Y FCF Growth</span>
              <span className="text-base font-semibold text-[var(--ink-primary)]">
                {liveValuation.reverse_dcf.applicable
                  ? formatPercent(liveValuation.reverse_dcf.implied_fcf_growth_5y, 1, true)
                  : 'N/A'}
              </span>
            </div>
          </div>
        </section>

        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4 lg:col-span-7">
          <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
            5-Year Financial Trends (Revenue, FCF &amp; ROIC)
          </h2>
          <p className="text-xs text-[var(--ink-secondary)]">
            USD billions on left axis; ROIC (%) on right axis.
          </p>
          <div className="mt-3 h-64 w-full min-w-0 overflow-hidden">
            <ResponsiveContainer width="100%" height="100%" minWidth={0}>
              <ComposedChart data={historicalChartData} margin={{ top: 8, right: 12, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--chart-grid)" />
                <XAxis dataKey="year" tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }} />
                <YAxis
                  yAxisId="left"
                  tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }}
                  tickFormatter={(v) => `$${v}B`}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fill: 'var(--ink-secondary)', fontSize: 11 }}
                  tickFormatter={(v) => `${v}%`}
                />
                <RechartsTooltip
                  contentStyle={{
                    backgroundColor: 'var(--surface-card)',
                    borderColor: 'var(--border-strong)',
                    color: 'var(--ink-primary)',
                    fontSize: '12px',
                  }}
                />
                <Bar yAxisId="left" dataKey="revenueB" name="Revenue ($B)" fill="var(--chart-base)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Bar yAxisId="left" dataKey="fcfB" name="FCF ($B)" fill="var(--chart-bull)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="roicPct"
                  name="ROIC (%)"
                  stroke="var(--chart-amber)"
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {uniqueRates.length > 0 && uniqueMultiples.length > 0 && (
        <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
          <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
            Reverse-DCF Sensitivity Matrix (Discount Rate × Terminal Multiple)
          </h2>
          <p className="text-xs text-[var(--ink-secondary)]">
            Each cell shows Fair Value per Share and Upside / Downside versus current price.
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[540px] border-collapse text-xs tabular-nums">
              <thead>
                <tr className="border-b border-[var(--border-hairline)] bg-[var(--surface-subtle)] text-[11px] font-semibold text-[var(--ink-muted)]">
                  <th className="px-3 py-2 text-left">WACC / Term. Mult.</th>
                  {uniqueMultiples.map((m) => (
                    <th key={m} className="px-3 py-2 text-right">
                      {formatMultiple(m, 0)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {uniqueRates.map((r) => (
                  <tr key={r}>
                    <td className="px-3 py-2 font-semibold text-[var(--ink-secondary)]">
                      {formatPercent(r, 1)}
                    </td>
                    {uniqueMultiples.map((m) => {
                      const cell = sensitivityGrid.find(
                        (c) => c.discount_rate === r && c.terminal_multiple === m,
                      );
                      const upside = cell?.upside_pct ?? null;
                      const cellTone =
                        upside !== null && upside >= 0.15
                          ? 'bg-[var(--semantic-bull-soft)] text-[var(--semantic-bull)]'
                          : upside !== null && upside <= -0.15
                            ? 'bg-[var(--semantic-bear-soft)] text-[var(--semantic-bear)]'
                            : 'text-[var(--ink-primary)]';
                      return (
                        <td key={`${r}-${m}`} className={cn('px-3 py-2 text-right', cellTone)}>
                          <div className="font-semibold">
                            {formatCurrency(cell?.fair_value_per_share)}
                          </div>
                          <div className="text-[10px] opacity-80">
                            {formatPercent(upside, 0, true)}
                          </div>
                        </td>
                      );
                    })}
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