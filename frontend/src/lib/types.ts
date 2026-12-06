export type BusinessModelType =
  | 'operating'
  | 'software'
  | 'bank'
  | 'insurance'
  | 'reit'
  | 'utility'
  | 'commodity'
  | 'biopharma'
  | 'conglomerate'
  | 'distressed';

export type RiskGateStatus = 'CLEAR' | 'CAUTION' | 'VETO' | 'INSUFFICIENT_DATA';
export type ThesisStance = 'Buy' | 'Watch' | 'Pass / Cash' | 'Avoid';

export interface HealthResponse {
  status: string;
  db_path: string;
  wal_mode: boolean;
  schema_version: number;
  offline_fixture_mode: boolean;
  providers_configured: Record<string, boolean>;
  primary_llm?: string;
  secondary_llm?: string;
  watchlist_count: number;
  available_fixture_tickers: string[];
}

export interface WatchlistItem {
  ticker: string;
  company_name: string;
  sector: string;
  business_model: BusinessModelType;
  latest_price: number | null;
  fair_value_base: number | null;
  margin_of_safety_base: number | null;
  as_of_date: string | null;
  risk_gate_status: RiskGateStatus | string;
  business_quality_tier: string;
  valuation_tier: string;
  last_analyzed_at: string | null;
  has_dossier: boolean;
  is_placeholder_fixture: boolean;
}

export interface SecurityMasterRecord {
  ticker: string;
  cik?: string;
  company_name?: string;
  sector?: string;
  industry?: string;
  business_model?: string;
  exchange?: string;
  status?: string;
  delisted_date?: string | null;
  fiscal_year_end_mmdd?: string | null;
  updated_at?: string;
}

export interface ForensicScores {
  piotroski_f_score: number | null;
  piotroski_available_components: number;
  altman_z_score: number | null;
  altman_zone: string;
  beneish_m_score: number | null;
  beneish_manipulation_flag: boolean;
  sloan_accruals_ratio: number | null;
  fcf_to_net_income: number | null;
  ocf_to_net_income: number | null;
}

export interface PriceMomentumMetrics {
  latest_price: number | null;
  latest_trade_date: string | null;
  price_source: string;
  bars_count: number;
  momentum_12_1m: number | null;
  momentum_6m: number | null;
  momentum_1m: number | null;
  annualized_volatility: number | null;
  max_drawdown_1y: number | null;
  price_vs_200d_sma: number | null;
  avg_daily_dollar_volume_20d: number | null;
}

export interface InsiderActivitySummary {
  open_market_buy_count: number;
  open_market_sell_count: number;
  net_insider_shares: number;
  net_insider_value_usd: number;
  distinct_officer_buyers: number;
}

export interface YearlyFinancialSnapshot {
  fiscal_year: number;
  period_end: string;
  filed_at: string;
  revenue: number | null;
  gross_profit: number | null;
  operating_income: number | null;
  net_income: number | null;
  operating_cash_flow: number | null;
  capex: number | null;
  free_cash_flow: number | null;
  sbc_adjusted_fcf: number | null;
  ebitda: number | null;
  stock_based_comp: number | null;
  interest_expense: number | null;
  total_debt: number | null;
  cash_total: number | null;
  net_debt: number | null;
  total_assets: number | null;
  total_liabilities: number | null;
  shareholders_equity: number | null;
  shares_diluted: number | null;
  roic: number | null;
  roe: number | null;
  gross_margin: number | null;
  operating_margin: number | null;
  fcf_margin: number | null;
}

export interface QuantMetricsReport {
  ticker: string;
  as_of_date: string | null;
  business_model: string;
  reporting_basis: string;
  latest_fiscal_year: number | null;
  latest_period_end: string | null;
  latest_filed_at: string | null;
  current_price: number | null;
  shares_diluted: number | null;
  common_shares_outstanding: number | null;
  market_cap: number | null;
  total_debt: number | null;
  cash_total: number | null;
  net_debt: number | null;
  enterprise_value: number | null;
  revenue: number | null;
  gross_profit: number | null;
  operating_income: number | null;
  net_income: number | null;
  operating_cash_flow: number | null;
  capex: number | null;
  free_cash_flow: number | null;
  sbc_adjusted_fcf: number | null;
  ebitda: number | null;
  ffo: number | null;
  stock_based_comp: number | null;
  interest_expense: number | null;
  shareholders_equity: number | null;
  total_assets: number | null;
  revenue_growth_1y: number | null;
  revenue_cagr_3y: number | null;
  revenue_cagr_5y: number | null;
  operating_income_cagr_3y: number | null;
  fcf_cagr_3y: number | null;
  gross_margin: number | null;
  operating_margin: number | null;
  net_margin: number | null;
  fcf_margin: number | null;
  operating_margin_delta_3y: number | null;
  roic: number | null;
  incremental_roic_3y: number | null;
  roe: number | null;
  roa: number | null;
  gross_profitability: number | null;
  interest_coverage: number | null;
  net_debt_to_ebitda: number | null;
  debt_to_equity: number | null;
  equity_to_assets: number | null;
  current_ratio: number | null;
  share_dilution_1y: number | null;
  share_dilution_3y_cagr: number | null;
  sbc_to_revenue: number | null;
  sbc_to_fcf: number | null;
  shareholder_yield: number | null;
  consecutive_negative_fcf_years: number;
  fcf_yield: number | null;
  sbc_adj_fcf_yield: number | null;
  earnings_yield: number | null;
  ev_to_ebit: number | null;
  ev_to_ebitda: number | null;
  pe_ratio: number | null;
  pb_ratio: number | null;
  ev_to_sales: number | null;
  price_to_ffo: number | null;
  forensics: ForensicScores;
  momentum: PriceMomentumMetrics;
  insider_activity: InsiderActivitySummary;
  yearly_history: YearlyFinancialSnapshot[];
  missing_metrics: string[];
  data_completeness: number;
}

export interface ValuationAssumptions {
  discount_rate: number;
  terminal_multiple: number;
  terminal_growth_rate: number;
  projection_years: number;
  use_sbc_adjusted_fcf: boolean;
  risk_free_rate: number;
  equity_risk_premium: number;
  monte_carlo_runs: number;
  random_seed: number;
}

export interface SensitivityCell {
  discount_rate: number;
  terminal_multiple: number;
  implied_fcf_growth: number | null;
  fair_value_per_share: number | null;
  upside_pct: number | null;
}

export interface ReverseDcfResult {
  applicable: boolean;
  reason_if_inapplicable: string | null;
  base_fcf_used: number | null;
  fcf_basis: string;
  implied_fcf_growth_5y: number | null;
  converged: boolean;
  historical_fcf_cagr_3y: number | null;
  expectations_gap: number | null;
  sensitivity_grid: SensitivityCell[];
}

export interface HorizonScenario {
  horizon: string;
  years: number;
  bear_price: number | null;
  base_price: number | null;
  bull_price: number | null;
  expected_price: number | null;
  expected_total_return: number | null;
  expected_cagr: number | null;
  bear_prob: number;
  base_prob: number;
  bull_prob: number;
}

export interface MonteCarloDistribution {
  applicable: boolean;
  runs: number;
  p10_price: number | null;
  p25_price: number | null;
  p50_price: number | null;
  p75_price: number | null;
  p90_price: number | null;
  prob_above_current_price: number | null;
  prob_above_hurdle_cagr: number | null;
}

export interface ValuationReport {
  ticker: string;
  primary_methodology: string;
  applicable: boolean;
  current_price: number | null;
  assumptions: ValuationAssumptions;
  fair_value_low: number | null;
  fair_value_base: number | null;
  fair_value_high: number | null;
  margin_of_safety_base: number | null;
  liquidation_floor_per_share: number | null;
  dcf_fair_value_per_share: number | null;
  residual_income_per_share: number | null;
  ffo_multiple_per_share: number | null;
  normalized_ebit_multiple_per_share: number | null;
  reverse_dcf: ReverseDcfResult;
  scenarios: HorizonScenario[];
  monte_carlo: MonteCarloDistribution;
  business_quality_tier: string;
  valuation_tier: string;
  reinvestment_sanity_notes: string[];
  uncertainty_band: string;
}

export interface RiskFlag {
  code: string;
  severity: string;
  title: string;
  detail: string;
  metric_value: number | null;
  threshold: number | null;
  cache_record_id: string | null;
  filing_section: string | null;
}

export interface RiskGateResult {
  ticker: string;
  status: RiskGateStatus | string;
  is_overridable: boolean;
  veto_count: number;
  caution_count: number;
  missing_required_inputs: string[];
  flags: RiskFlag[];
  summary: string;
}

export interface LLMRouteAssignment {
  role: string;
  provider_name: string;
  model: string;
  is_offline_deterministic: boolean;
}

export interface NumericAssertion {
  metric_key: string;
  claimed_value: number;
  unit: string;
}

export interface StructuredClaim {
  claim_id: string;
  category: string;
  statement: string;
  supporting_evidence: string[];
  contradictory_evidence: string[];
  assumptions: string[];
  cache_record_id: string;
  filing_section: string;
  numeric_assertions: NumericAssertion[];
  confidence: string;
}

export interface SpecialistMemo {
  role: string;
  summary: string;
  key_findings: string[];
  claims: StructuredClaim[];
  red_flags: string[];
  open_questions: string[];
}

export interface AdversarialCase {
  side: string;
  headline: string;
  thesis_summary: string;
  core_arguments: string[];
  key_risks_or_falsifiers: string[];
  claims: StructuredClaim[];
}

export interface NumericCheckDetail {
  metric_key: string;
  claimed_value: number;
  expected_value: number | null;
  within_tolerance: boolean;
  detail: string;
}

export interface ClaimVerificationResult {
  claim_id: string;
  source_role: string;
  category: string;
  citation_valid: boolean;
  cache_record_id: string;
  status: string;
  numeric_checks: NumericCheckDetail[];
  issues: string[];
}

export interface VerificationSummary {
  total_claims: number;
  verified_count: number;
  qualitative_grounded_count: number;
  mismatch_count: number;
  missing_citation_count: number;
  unverified_metric_count: number;
  all_citations_valid: boolean;
  has_numeric_mismatch: boolean;
  claim_results: ClaimVerificationResult[];
}

export interface QualitativeResearchReport {
  ticker: string;
  as_of_date: string | null;
  is_offline_deterministic: boolean;
  route_assignments: LLMRouteAssignment[];
  specialists: SpecialistMemo[];
  bull_case: AdversarialCase;
  bear_case: AdversarialCase;
  verification: VerificationSummary;
  prompt_injection_warnings: string[];
  synthesis_warnings: string[];
}

export interface ProviderFreshness {
  provider: string;
  record_type: string;
  cache_record_id: string;
  as_of_date: string;
  filed_at: string | null;
  retrieved_at: string;
  ttl_seconds: number;
  cache_hit: boolean;
  status: string;
  error_message: string | null;
}

export interface PriceBar {
  ticker: string;
  trade_date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  adj_close: number;
  volume: number;
  cache_record_id: string;
}

export interface FilingMetadata {
  accession_no: string;
  ticker: string;
  cik: string;
  form_type: string;
  filed_at: string;
  accepted_at: string | null;
  report_date: string | null;
  primary_document: string;
  is_amendment: boolean;
  items: string[];
  description: string;
  cache_record_id: string;
}

export interface NewsItem {
  provider_article_id: string;
  ticker: string;
  headline: string;
  summary: string;
  source: string;
  url: string;
  published_at: string;
  cache_record_id: string;
}

export interface QuoteSnapshot {
  ticker: string;
  price: number;
  as_of_date: string;
  source: string;
  cache_record_id: string;
}

export interface MacroObservation {
  series_id: string;
  obs_date: string;
  realtime_start: string;
  value: number;
  cache_record_id: string;
}

export interface DossierPayload {
  run_id: string;
  ticker: string;
  company_name: string;
  cik: string;
  created_at: string;
  as_of_date: string | null;
  is_placeholder_fixture: boolean;
  security_master: SecurityMasterRecord | null;
  quant: QuantMetricsReport;
  valuation: ValuationReport;
  risk_gate: RiskGateResult;
  qualitative: QualitativeResearchReport;
  freshness: ProviderFreshness[];
  recent_prices: PriceBar[];
  recent_filings: FilingMetadata[];
  news_items: NewsItem[];
  quote: QuoteSnapshot | null;
  macro_observations: MacroObservation[];
  reconciliation_warnings: string[];
  provider_errors: Record<string, string>;
  primary_cache_ids: Record<string, string>;
}

export interface RecalculateResponse {
  ticker: string;
  assumptions: ValuationAssumptions;
  valuation: ValuationReport;
  elapsed_ms: number;
}

export interface EvidenceChunkSnippet {
  form_type: string;
  section_title: string;
  filed_at: string;
  chunk_index: number;
  content: string;
  highlighted_snippet: string | null;
}

export interface EvidenceResponse {
  cache_record_id: string;
  ticker: string;
  provider: string;
  record_type: string;
  endpoint_or_accession: string;
  as_of_date: string;
  filed_at: string | null;
  retrieved_at: string;
  ttl_seconds: number;
  status: string;
  summary_text: string;
  chunks: EvidenceChunkSnippet[];
  raw_preview: Record<string, unknown> | unknown[] | null;
}

export interface ThesisCheckpoint {
  id: string;
  ticker: string;
  run_id: string | null;
  stance: ThesisStance | string;
  conviction_notes: string;
  kpis: Array<Record<string, unknown>>;
  invalidation_triggers: string[];
  catalysts: Array<Record<string, unknown>>;
  valuation_snapshot: Record<string, unknown>;
  horizon: string;
  expected_annual_return: number | null;
  confidence_band: string;
  supporting_evidence: string[];
  contradictory_evidence: string[];
  parent_checkpoint_id: string | null;
  created_at: string;
  version: number;
}

export interface KpiEvaluation {
  name: string;
  metric_key: string | null;
  operator: string;
  target_value: number | null;
  actual_value: number | null;
  status: string;
  detail: string;
}

export interface ThesisHealthReport {
  ticker: string;
  checkpoint_id: string;
  checkpoint_version: number;
  original_stance: string;
  impact_status: string;
  recommended_stance: string;
  price_at_checkpoint: number | null;
  current_price: number | null;
  price_change_since_checkpoint: number | null;
  fundamental_deterioration_detected: boolean;
  price_volatility_only: boolean;
  thesis_intact_but_expensive: boolean;
  kpi_evaluations: KpiEvaluation[];
  triggered_invalidations: string[];
  material_events_reviewed: string[];
  rationale: string;
}

export interface ThesisListResponse {
  ticker: string;
  checkpoints: ThesisCheckpoint[];
  latest_health: ThesisHealthReport | null;
}

export interface ThesisCreateRequest {
  stance: ThesisStance;
  conviction_notes: string;
  kpis: Array<{ name: string; metric_key?: string; operator?: string; target_value?: number }>;
  invalidation_triggers: string[];
  catalysts: Array<{ label: string; probability: number; horizon?: string }>;
  horizon: string;
  supporting_evidence: string[];
  contradictory_evidence: string[];
  run_id?: string | null;
}

export interface SignalPillarScores {
  quality_score: number | null;
  valuation_score: number | null;
  momentum_score: number | null;
  capital_allocation_score: number | null;
  pillar_coverage: number;
  missing_signals: string[];
}

export interface RankedOpportunity {
  ticker: string;
  company_name: string;
  sector: string;
  business_model: string;
  current_price: number | null;
  fair_value_base: number | null;
  margin_of_safety_base: number | null;
  business_quality_tier: string;
  valuation_tier: string;
  risk_gate_status: RiskGateStatus | string;
  eligibility: { eligible: boolean; exclusion_reasons: string[] };
  pillars: SignalPillarScores;
  medium_term_score: number | null;
  long_term_score: number | null;
  medium_term_rank: number | null;
  long_term_rank: number | null;
  research_priority_score: number;
  research_priority_tier: string;
  archetypes: { tags: string[]; evidence: string[] };
  peer_comparison: {
    sector: string;
    sector_peer_count: number;
    peer_tickers: string[];
    sector_median_roic: number | null;
    sector_median_ev_to_ebit: number | null;
    sector_median_fcf_yield: number | null;
    sector_median_momentum_12_1m: number | null;
    roic_vs_sector_median: number | null;
    fcf_yield_vs_sector_median: number | null;
  };
  data_completeness: number;
  is_provisional_weights: boolean;
}

export interface DiscoveryRunResult {
  as_of_date: string | null;
  model_version: string;
  is_provisional: boolean;
  provisional_disclaimer: string;
  universe_size: number;
  eligible_count: number;
  vetoed_count: number;
  opportunities: RankedOpportunity[];
  ranked_medium_term: string[];
  ranked_long_term: string[];
  undervalued_compounders: string[];
  potential_value_traps: string[];
  quality_deteriorations: string[];
  research_queue: string[];
}

export interface PortfolioHolding {
  ticker: string;
  shares: number;
  avg_cost: number;
  sector: string;
  business_model: string;
  acquired_at: string | null;
  notes: string;
  updated_at?: string;
}

export interface PositionAnalytics {
  ticker: string;
  sector: string;
  shares: number;
  avg_cost: number;
  current_price: number;
  market_value_usd: number;
  weight: number;
  unrealized_pnl_usd: number;
  unrealized_return: number;
  annualized_volatility: number | null;
  beta_vs_benchmark: number | null;
  exceeds_position_limit: boolean;
  long_term_tax_eligible: boolean;
}

export interface StressTestScenario {
  scenario_id: string;
  name: string;
  market_shock: number;
  rate_shock_bps: number;
  estimated_portfolio_return: number;
  estimated_pnl_usd: number;
}

export interface SizingRecommendation {
  ticker: string;
  current_weight: number;
  equal_weight_target: number;
  inverse_vol_target: number;
  recommended_weight: number;
  rationale: string;
}

export interface PortfolioDecision {
  ticker: string;
  action: string;
  current_weight: number;
  target_weight: number;
  weight_delta: number;
  risk_gate_status: string;
  expected_annual_return: number | null;
  spread_over_risk_free: number | null;
  spread_over_benchmark: number | null;
  estimated_trade_value_usd: number;
  estimated_transaction_cost_usd: number;
  estimated_tax_impact_usd: number;
  rationale: string;
  warnings: string[];
}

export interface PortfolioIntelligenceReport {
  as_of_date: string | null;
  cash_usd: number;
  equity_value_usd: number;
  total_value_usd: number;
  cash_weight: number;
  positions: PositionAnalytics[];
  sector_weights: Record<string, number>;
  concentration_alerts: string[];
  covariance: {
    tickers: string[];
    shrinkage_intensity: number;
    average_pairwise_correlation: number | null;
    portfolio_annualized_volatility: number | null;
    effective_n_positions: number | null;
    diversification_ratio: number | null;
  };
  portfolio_beta: number | null;
  historical_max_drawdown: number | null;
  expected_shortfall_95_daily: number | null;
  stress_tests: StressTestScenario[];
  sizing_recommendations: SizingRecommendation[];
  decisions: PortfolioDecision[];
  opportunity_cost_notes: string[];
}

export interface PortfolioResponse {
  holdings: PortfolioHolding[];
  report: PortfolioIntelligenceReport;
}

export interface EquityCurvePoint {
  trade_date: string;
  equity_usd: number;
  cumulative_return: number;
  drawdown: number;
}

export interface StrategyPerformanceMetrics {
  strategy_id: string;
  strategy_version: string;
  start_date: string;
  end_date: string;
  trading_days: number;
  initial_capital_usd: number;
  final_equity_usd: number;
  total_return: number;
  cagr: number;
  annualized_volatility: number;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  information_ratio: number | null;
  benchmark_relative_return: number | null;
  max_drawdown: number;
  max_drawdown_duration_days: number;
  turnover_ratio: number;
  total_transaction_costs_usd: number;
  win_rate_daily: number;
  profit_factor: number | null;
  rebalance_count: number;
  trade_count: number;
}

export interface StrategyRunResult {
  metrics: StrategyPerformanceMetrics;
  equity_curve: EquityCurvePoint[];
}

export interface ValidationLabReport {
  as_of_start: string;
  as_of_end: string;
  universe_tickers: string[];
  strategy_results: Record<string, StrategyRunResult>;
  bias_disclosures: string[];
  leaderboard_by_sharpe: string[];
  summary: string;
}

export interface ValidationRunResponse {
  report: ValidationLabReport;
  persisted_experiment_ids: string[];
}

export interface CalibrationBucket {
  bucket_label: string;
  count: number;
  mean_predicted_prob: number;
  observed_frequency: number;
}

export interface CalibrationReport {
  sample_count: number;
  brier_score: number | null;
  skill_score_vs_climatology: number | null;
  base_rate: number | null;
  mean_predicted_prob: number | null;
  calibration_bias: number | null;
  buckets: CalibrationBucket[];
}

export interface CatalystOutcomeRecord {
  id: string;
  thesis_checkpoint_id: string;
  ticker: string;
  catalyst_label: string;
  predicted_probability: number;
  outcome_occurred: boolean;
  resolved_at: string;
  notes: string;
  created_at: string;
}

export interface ValidationExperimentRecord {
  experiment_id: string;
  strategy_id: string;
  strategy_version: string;
  as_of_start: string;
  as_of_end: string;
  universe_tickers: string[];
  metrics: Record<string, unknown>;
  bias_disclosures: string[];
  status: string;
  notes: string;
  created_at: string;
}

export interface CalibrationOverviewResponse {
  calibration: CalibrationReport;
  outcomes: CatalystOutcomeRecord[];
  experiments: ValidationExperimentRecord[];
}

export interface PipelineStageState {
  stage: string;
  label: string;
  status: 'pending' | 'running' | 'complete' | 'error';
  elapsedMs?: number;
  meta?: string;
}