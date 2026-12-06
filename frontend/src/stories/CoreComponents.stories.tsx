import * as Tooltip from '@radix-ui/react-tooltip';
import type { Meta, StoryObj } from '@storybook/react';
import { EvidenceDrawer } from '../components/EvidenceDrawer';
import { KpiStrip } from '../components/KpiStrip';
import { RiskGateBanner } from '../components/RiskGateBanner';
import type {
  EvidenceResponse,
  QuantMetricsReport,
  RiskGateResult,
  ValuationReport,
} from '../lib/types';

const SAMPLE_VETO: RiskGateResult = {
  ticker: 'VETO',
  status: 'VETO',
  is_overridable: false,
  veto_count: 2,
  caution_count: 1,
  missing_required_inputs: [],
  summary: 'Non-overridable VETO triggered by going-concern language and negative interest coverage.',
  flags: [
    {
      code: 'GOING_CONCERN',
      severity: 'VETO',
      title: 'Going Concern Warning in 10-K',
      detail: 'Substantial doubt about ability to continue as a going concern detected in Note 2.',
      metric_value: null,
      threshold: null,
      cache_record_id: 'sec_veto_10k',
      filing_section: '10-K Note 2',
    },
    {
      code: 'SOLVENCY_COVERAGE',
      severity: 'VETO',
      title: 'Interest Coverage Below 1.5x',
      detail: 'Operating income fails to cover contractual interest obligations.',
      metric_value: 0.65,
      threshold: 1.5,
      cache_record_id: 'sec_veto_facts',
      filing_section: 'Income Statement',
    },
  ],
};

const SAMPLE_CLEAR: RiskGateResult = {
  ticker: 'ACME',
  status: 'CLEAR',
  is_overridable: false,
  veto_count: 0,
  caution_count: 0,
  missing_required_inputs: [],
  summary: 'All solvency, cash-flow, dilution, and filing red-flag checks passed.',
  flags: [],
};

const SAMPLE_INSUFFICIENT: RiskGateResult = {
  ticker: 'NEWCO',
  status: 'INSUFFICIENT_DATA',
  is_overridable: false,
  veto_count: 0,
  caution_count: 0,
  missing_required_inputs: ['operating_cash_flow', 'interest_expense'],
  summary: 'Insufficient required inputs to grant a CLEAR assessment.',
  flags: [],
};

const SAMPLE_QUANT: QuantMetricsReport = {
  ticker: 'ACME',
  as_of_date: '2026-11-30',
  business_model: 'operating',
  reporting_basis: 'TTM',
  latest_fiscal_year: 2025,
  latest_period_end: '2026-09-30',
  latest_filed_at: '2026-10-28',
  current_price: 145.0,
  shares_diluted: 100_000_000,
  common_shares_outstanding: 98_000_000,
  market_cap: 14_500_000_000,
  total_debt: 1_200_000_000,
  cash_total: 2_100_000_000,
  net_debt: -900_000_000,
  enterprise_value: 13_600_000_000,
  revenue: 6_200_000_000,
  gross_profit: 3_410_000_000,
  operating_income: 1_488_000_000,
  net_income: 1_140_000_000,
  operating_cash_flow: 1_390_000_000,
  capex: 240_000_000,
  free_cash_flow: 1_150_000_000,
  sbc_adjusted_fcf: 1_060_000_000,
  ebitda: 1_680_000_000,
  ffo: null,
  stock_based_comp: 90_000_000,
  interest_expense: 42_000_000,
  shareholders_equity: 5_100_000_000,
  total_assets: 7_400_000_000,
  revenue_growth_1y: 0.14,
  revenue_cagr_3y: 0.125,
  revenue_cagr_5y: 0.118,
  operating_income_cagr_3y: 0.15,
  fcf_cagr_3y: 0.142,
  gross_margin: 0.55,
  operating_margin: 0.24,
  net_margin: 0.184,
  fcf_margin: 0.185,
  operating_margin_delta_3y: 0.025,
  roic: 0.264,
  incremental_roic_3y: 0.312,
  roe: 0.223,
  roa: 0.154,
  gross_profitability: 0.46,
  interest_coverage: 35.4,
  net_debt_to_ebitda: -0.54,
  debt_to_equity: 0.23,
  equity_to_assets: 0.69,
  current_ratio: 2.8,
  share_dilution_1y: -0.015,
  share_dilution_3y_cagr: -0.012,
  sbc_to_revenue: 0.014,
  sbc_to_fcf: 0.078,
  shareholder_yield: 0.032,
  consecutive_negative_fcf_years: 0,
  fcf_yield: 0.079,
  sbc_adj_fcf_yield: 0.073,
  earnings_yield: 0.078,
  ev_to_ebit: 9.1,
  ev_to_ebitda: 8.1,
  pe_ratio: 12.7,
  pb_ratio: 2.8,
  ev_to_sales: 2.2,
  price_to_ffo: null,
  forensics: {
    piotroski_f_score: 8,
    piotroski_available_components: 9,
    altman_z_score: 5.4,
    altman_zone: 'safe',
    beneish_m_score: -2.45,
    beneish_manipulation_flag: false,
    sloan_accruals_ratio: -0.03,
    fcf_to_net_income: 1.01,
    ocf_to_net_income: 1.22,
  },
  momentum: {
    latest_price: 145,
    latest_trade_date: '2026-11-30',
    price_source: 'tiingo',
    bars_count: 260,
    momentum_12_1m: 0.24,
    momentum_6m: 0.12,
    momentum_1m: 0.03,
    annualized_volatility: 0.21,
    max_drawdown_1y: -0.14,
    price_vs_200d_sma: 0.08,
    avg_daily_dollar_volume_20d: 85_000_000,
  },
  insider_activity: {
    open_market_buy_count: 3,
    open_market_sell_count: 0,
    net_insider_shares: 18000,
    net_insider_value_usd: 2_500_000,
    distinct_officer_buyers: 2,
  },
  yearly_history: [],
  missing_metrics: [],
  data_completeness: 0.96,
};

const SAMPLE_VALUATION: ValuationReport = {
  ticker: 'ACME',
  primary_methodology: 'dcf_and_normalized_ebit_blend',
  applicable: true,
  current_price: 145.0,
  assumptions: {
    discount_rate: 0.1,
    terminal_multiple: 16,
    terminal_growth_rate: 0.025,
    projection_years: 5,
    use_sbc_adjusted_fcf: true,
    risk_free_rate: 0.042,
    equity_risk_premium: 0.05,
    monte_carlo_runs: 500,
    random_seed: 42,
  },
  fair_value_low: 168.0,
  fair_value_base: 210.5,
  fair_value_high: 254.0,
  margin_of_safety_base: 0.311,
  liquidation_floor_per_share: null,
  dcf_fair_value_per_share: 212.0,
  residual_income_per_share: null,
  ffo_multiple_per_share: null,
  normalized_ebit_multiple_per_share: 209.0,
  reverse_dcf: {
    applicable: true,
    reason_if_inapplicable: null,
    base_fcf_used: 1_060_000_000,
    fcf_basis: 'sbc_adjusted_fcf',
    implied_fcf_growth_5y: 0.042,
    converged: true,
    historical_fcf_cagr_3y: 0.142,
    expectations_gap: -0.1,
    sensitivity_grid: [],
  },
  scenarios: [],
  monte_carlo: {
    applicable: true,
    runs: 500,
    p10_price: 162,
    p25_price: 185,
    p50_price: 211,
    p75_price: 238,
    p90_price: 265,
    prob_above_current_price: 0.91,
    prob_above_hurdle_cagr: 0.72,
  },
  business_quality_tier: 'excellent_compounder',
  valuation_tier: 'undervalued',
  reinvestment_sanity_notes: [],
  uncertainty_band: 'moderate',
};

const SAMPLE_EVIDENCE: EvidenceResponse = {
  cache_record_id: 'sec_acme_10k_fy25',
  ticker: 'ACME',
  provider: 'sec_edgar',
  record_type: 'filing_10k',
  endpoint_or_accession: '0000000001-25-000010',
  as_of_date: '2026-02-15',
  filed_at: '2026-02-15',
  retrieved_at: '2026-12-03T12:00:00Z',
  ttl_seconds: 86400,
  status: 'fresh',
  summary_text: 'FY2025 Form 10-K with MD&A and Liquidity disclosures.',
  chunks: [
    {
      form_type: '10-K',
      section_title: 'Item 7 — MD&A',
      filed_at: '2026-02-15',
      chunk_index: 0,
      content: 'Operating margins expanded 250 bps driven by recurring maintenance contracts.',
      highlighted_snippet: 'Operating margins expanded 250 bps driven by recurring maintenance contracts.',
    },
  ],
  raw_preview: { accession: '0000000001-25-000010', form: '10-K' },
};

const meta: Meta<typeof RiskGateBanner> = {
  title: 'Ofnir/CoreComponents',
  component: RiskGateBanner,
};

export default meta;
type Story = StoryObj<typeof RiskGateBanner>;

export const RiskGateVeto: Story = {
  args: { riskGate: SAMPLE_VETO },
};

export const RiskGateClear: Story = {
  args: { riskGate: SAMPLE_CLEAR },
};

export const RiskGateInsufficientData: Story = {
  args: { riskGate: SAMPLE_INSUFFICIENT },
};

export const KpiStripShowcase: Story = {
  render: () => (
    <Tooltip.Provider>
      <KpiStrip quant={SAMPLE_QUANT} valuation={SAMPLE_VALUATION} />
    </Tooltip.Provider>
  ),
};

export const EvidenceDrawerOpen: Story = {
  render: () => (
    <EvidenceDrawer
      open={true}
      cacheRecordId={SAMPLE_EVIDENCE.cache_record_id}
      onOpenChange={() => {}}
      preloadedEvidence={SAMPLE_EVIDENCE}
    />
  ),
};