import * as Tooltip from '@radix-ui/react-tooltip';
import { Info } from 'lucide-react';
import {
  cn,
  formatCompactCurrency,
  formatCurrency,
  formatMultiple,
  formatPercent,
  humanizeToken,
} from '../lib/format';
import type { QuantMetricsReport, ValuationReport } from '../lib/types';

interface KpiItem {
  id: string;
  label: string;
  value: string;
  sublabel: string;
  tooltip: string;
  tone?: 'bull' | 'bear' | 'caution' | 'neutral';
}

export function KpiStrip({
  quant,
  valuation,
}: {
  quant: QuantMetricsReport;
  valuation: ValuationReport;
}) {
  const mos = valuation.margin_of_safety_base;
  const impliedGrowth = valuation.reverse_dcf?.implied_fcf_growth_5y;
  const histGrowth = valuation.reverse_dcf?.historical_fcf_cagr_3y;

  const items: KpiItem[] = [
    {
      id: 'roic',
      label: quant.business_model === 'bank' ? 'ROE' : 'ROIC',
      value:
        quant.business_model === 'bank'
          ? formatPercent(quant.roe, 1)
          : formatPercent(quant.roic, 1),
      sublabel:
        quant.incremental_roic_3y !== null
          ? `3Y Incr: ${formatPercent(quant.incremental_roic_3y, 1)}`
          : `Basis: ${quant.reporting_basis}`,
      tooltip:
        quant.business_model === 'bank'
          ? 'Return on Equity computed from latest fiscal / TTM net income over shareholders equity.'
          : 'NOPAT over invested capital (total debt + equity minus excess cash above 2% revenue floor).',
      tone:
        (quant.business_model === 'bank' ? quant.roe : quant.roic) !== null
          ? (quant.business_model === 'bank' ? (quant.roe ?? 0) >= 0.12 : (quant.roic ?? 0) >= 0.15)
            ? 'bull'
            : (quant.business_model === 'bank' ? (quant.roe ?? 0) < 0.06 : (quant.roic ?? 0) < 0.06)
              ? 'bear'
              : 'neutral'
          : 'neutral',
    },
    {
      id: 'fcf-yield',
      label: quant.business_model === 'software' ? 'SBC-Adj FCF Yield' : 'FCF Yield',
      value:
        quant.business_model === 'software'
          ? formatPercent(quant.sbc_adj_fcf_yield, 1)
          : formatPercent(quant.fcf_yield, 1),
      sublabel:
        quant.free_cash_flow !== null
          ? `FCF ${formatCompactCurrency(quant.free_cash_flow)}`
          : 'FCF unavailable',
      tooltip:
        'Free cash flow divided by market capitalization. Software models deduct stock-based compensation.',
      tone:
        (quant.fcf_yield ?? 0) >= 0.05
          ? 'bull'
          : quant.fcf_yield !== null && quant.fcf_yield < 0
            ? 'bear'
            : 'neutral',
    },
    {
      id: 'leverage',
      label: quant.business_model === 'bank' ? 'Equity / Assets' : 'Net Debt / EBITDA',
      value:
        quant.business_model === 'bank'
          ? formatPercent(quant.equity_to_assets, 1)
          : formatMultiple(quant.net_debt_to_ebitda, 1),
      sublabel:
        quant.interest_coverage !== null
          ? `Int. Cov ${formatMultiple(quant.interest_coverage, 1)}`
          : `Net Debt ${formatCompactCurrency(quant.net_debt)}`,
      tooltip:
        quant.business_model === 'bank'
          ? 'Common equity capital buffer divided by total assets.'
          : 'Total debt minus cash and short-term investments divided by EBITDA.',
      tone:
        quant.business_model === 'bank'
          ? (quant.equity_to_assets ?? 0) >= 0.08
            ? 'bull'
            : 'caution'
          : quant.net_debt_to_ebitda !== null && quant.net_debt_to_ebitda > 4.0
            ? 'bear'
            : quant.net_debt_to_ebitda !== null && quant.net_debt_to_ebitda <= 1.5
              ? 'bull'
              : 'neutral',
    },
    {
      id: 'reverse-dcf',
      label: 'Implied 5Y Growth',
      value: valuation.reverse_dcf?.applicable
        ? formatPercent(impliedGrowth, 1, true)
        : 'N/A',
      sublabel: valuation.reverse_dcf?.applicable
        ? histGrowth !== null
          ? `3Y Hist FCF ${formatPercent(histGrowth, 1, true)}`
          : `Basis: ${valuation.reverse_dcf.fcf_basis}`
        : humanizeToken(valuation.primary_methodology),
      tooltip:
        '5-year annualized FCF growth rate implied by the current market price at current discount rate and terminal multiple.',
      tone:
        impliedGrowth !== null && histGrowth !== null
          ? impliedGrowth <= histGrowth
            ? 'bull'
            : 'caution'
          : 'neutral',
    },
    {
      id: 'fair-value',
      label: 'Base Fair Value',
      value: formatCurrency(valuation.fair_value_base, 2),
      sublabel:
        mos !== null
          ? `MoS ${formatPercent(mos, 1, true)} · ${humanizeToken(valuation.valuation_tier)}`
          : humanizeToken(valuation.valuation_tier),
      tooltip:
        'Deterministic sector-aware fair value midpoint using the active valuation assumptions.',
      tone:
        mos !== null
          ? mos >= 0.15
            ? 'bull'
            : mos <= -0.15
              ? 'bear'
              : 'neutral'
          : 'neutral',
    },
    {
      id: 'completeness',
      label: 'Data Quality',
      value: formatPercent(quant.data_completeness, 0),
      sublabel:
        quant.forensics.piotroski_f_score !== null
          ? `Piotroski ${quant.forensics.piotroski_f_score}/9`
          : `${quant.missing_metrics.length} missing fields`,
      tooltip:
        'Share of required deterministic financial inputs available with point-in-time provenance.',
      tone:
        quant.data_completeness >= 0.85
          ? 'bull'
          : quant.data_completeness >= 0.65
            ? 'caution'
            : 'bear',
    },
  ];

  const valueToneClass: Record<string, string> = {
    bull: 'text-[var(--semantic-bull)]',
    bear: 'text-[var(--semantic-bear)]',
    caution: 'text-[var(--semantic-caution)]',
    neutral: 'text-[var(--ink-primary)]',
  };

  return (
    <section aria-label="Key financial indicators" data-testid="kpi-strip">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {items.map((item) => (
          <div
            key={item.id}
            className="flex min-w-0 flex-col justify-between rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-3.5"
          >
            <div className="flex items-center justify-between gap-1.5">
              <span className="text-[11px] font-semibold uppercase leading-tight tracking-wider text-[var(--ink-muted)]">
                {item.label}
              </span>
              <Tooltip.Root>
                <Tooltip.Trigger asChild>
                  <button
                    type="button"
                    aria-label={`Definition for ${item.label}`}
                    className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-[var(--ink-muted)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
                  >
                    <Info className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </Tooltip.Trigger>
                <Tooltip.Portal>
                  <Tooltip.Content
                    sideOffset={6}
                    className="z-50 max-w-xs rounded-lg border border-[var(--border-strong)] bg-[var(--surface-card)] px-3 py-2 text-xs text-[var(--ink-primary)] shadow-lg"
                  >
                    {item.tooltip}
                    <Tooltip.Arrow className="fill-[var(--border-strong)]" />
                  </Tooltip.Content>
                </Tooltip.Portal>
              </Tooltip.Root>
            </div>
            <div
              className={cn(
                'mt-2 text-xl font-semibold tracking-tight tabular-nums',
                valueToneClass[item.tone ?? 'neutral'],
              )}
            >
              {item.value}
            </div>
            <div className="mt-1 text-xs leading-snug text-[var(--ink-secondary)] tabular-nums">
              {item.sublabel}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}