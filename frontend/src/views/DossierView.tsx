import * as Tabs from '@radix-ui/react-tabs';
import { BookmarkPlus, RefreshCw, Sparkles } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { KpiStrip } from '../components/KpiStrip';
import { PipelineProgress } from '../components/PipelineProgress';
import { RiskGateBanner } from '../components/RiskGateBanner';
import { RiskGatePill, TierBadge } from '../components/StatusBadge';
import { recalculateValuation } from '../lib/api';
import {
  cn,
  formatCompactCurrency,
  formatCurrency,
  formatDate,
  humanizeToken,
} from '../lib/format';
import type {
  DossierPayload,
  PipelineStageState,
  ThesisListResponse,
  ValuationAssumptions,
  ValuationReport,
} from '../lib/types';
import { AdversarialTab } from './dossier/AdversarialTab';
import { SynthesisTab } from './dossier/SynthesisTab';
import { ThesisTab } from './dossier/ThesisTab';
import { ValuationTab } from './dossier/ValuationTab';

interface DossierViewProps {
  dossier: DossierPayload | null;
  theses: ThesisListResponse | null;
  analyzingTicker: string | null;
  pipelineStages: PipelineStageState[];
  error: string | null;
  onRefreshTicker: (ticker: string) => void;
  onOpenEvidence: (cacheRecordId: string, query?: string) => void;
  onOpenThesisDialog: () => void;
  onRetry: () => void;
  onOpenDiscovery: () => void;
}

export function DossierView({
  dossier,
  theses,
  analyzingTicker,
  pipelineStages,
  error,
  onRefreshTicker,
  onOpenEvidence,
  onOpenThesisDialog,
  onRetry,
  onOpenDiscovery,
}: DossierViewProps) {
  const [activeTab, setActiveTab] = useState('synthesis');
  const [selectedHorizon, setSelectedHorizon] = useState<'12m' | '3y' | '5y'>('3y');
  const [liveValuation, setLiveValuation] = useState<ValuationReport | null>(null);
  const [assumptions, setAssumptions] = useState<ValuationAssumptions | null>(null);
  const [recalcMs, setRecalcMs] = useState<number | null>(null);
  const [recalcBusy, setRecalcBusy] = useState(false);
  const debounceRef = useRef<number | null>(null);

  useEffect(() => {
    if (dossier) {
      setLiveValuation(dossier.valuation);
      setAssumptions(dossier.valuation.assumptions);
      setRecalcMs(null);
    }
  }, [dossier]);

  const triggerRecalculate = useCallback((ticker: string, next: ValuationAssumptions) => {
    setAssumptions(next);
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(async () => {
      setRecalcBusy(true);
      try {
        const res = await recalculateValuation(ticker, next);
        setLiveValuation(res.valuation);
        setRecalcMs(res.elapsed_ms);
      } catch {
        // retain previous deterministic valuation on transient error
      } finally {
        setRecalcBusy(false);
      }
    }, 100);
  }, []);

  useEffect(
    () => () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    },
    [],
  );

  if (analyzingTicker) {
    return <PipelineProgress ticker={analyzingTicker} stages={pipelineStages} />;
  }

  if (error && !dossier) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] p-5"
      >
        <h2 className="text-sm font-bold text-[var(--semantic-bear)]">Unable to load Equity Dossier</h2>
        <p className="mt-1 text-sm text-[var(--ink-primary)]">{error}</p>
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry Analysis
        </button>
      </div>
    );
  }

  if (!dossier || !liveValuation || !assumptions) {
    return (
      <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-8 text-center">
        <Sparkles className="mx-auto h-8 w-8 text-[var(--ink-muted)]" aria-hidden="true" />
        <h2 className="mt-3 text-base font-semibold text-[var(--ink-primary)]">
          No Equity Dossier Selected
        </h2>
        <p className="mx-auto mt-1 max-w-md text-sm text-[var(--ink-secondary)]">
          Press{' '}
          <kbd className="rounded border border-[var(--border-strong)] px-1.5 py-0.5 font-mono text-xs">
            Ctrl+K
          </kbd>{' '}
          or select a ticker from the Watchlist or Discovery Screener to run the deterministic quant,
          Hard Risk Gate, and adversarial research pipeline.
        </p>
        <button
          type="button"
          onClick={onOpenDiscovery}
          className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)]"
        >
          Open Opportunity Discovery
        </button>
      </div>
    );
  }

  const { quant, risk_gate: riskGate } = dossier;

  return (
    <div className="space-y-4" data-testid="dossier-view">
      <section className="sticky top-0 z-20 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)]/95 p-4 shadow-xs backdrop-blur-sm">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-mono text-2xl font-bold tracking-tight text-[var(--ink-primary)]">
                {dossier.ticker}
              </h1>
              <span className="truncate text-base font-medium text-[var(--ink-secondary)]">
                {dossier.company_name}
              </span>
              <RiskGatePill status={riskGate.status} />
              <TierBadge label={humanizeToken(quant.business_model)} tone="blue" />
              {dossier.is_placeholder_fixture && (
                <TierBadge label="Offline Fixture Data" tone="caution" />
              )}
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--ink-secondary)] tabular-nums">
              <span className="text-base font-semibold text-[var(--ink-primary)]">
                {formatCurrency(liveValuation.current_price)}
              </span>
              <span>Mkt Cap {formatCompactCurrency(quant.market_cap)}</span>
              <span>EV {formatCompactCurrency(quant.enterprise_value)}</span>
              <span>As-of {formatDate(dossier.as_of_date ?? quant.latest_period_end)}</span>
              <span>Quality: {humanizeToken(liveValuation.business_quality_tier)}</span>
              <span>Valuation: {humanizeToken(liveValuation.valuation_tier)}</span>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onRefreshTicker(dossier.ticker)}
              className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-3.5 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-hover)]"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Run Refresh
            </button>
            <button
              type="button"
              onClick={onOpenThesisDialog}
              className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-3.5 text-xs font-semibold text-[var(--accent-primary-ink)] hover:opacity-90"
            >
              <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
              Save Thesis
            </button>
          </div>
        </div>
      </section>

      <RiskGateBanner riskGate={riskGate} onInspectEvidence={onOpenEvidence} />

      <KpiStrip quant={quant} valuation={liveValuation} />

      <Tabs.Root value={activeTab} onValueChange={setActiveTab} className="space-y-4">
        <Tabs.List
          aria-label="Dossier sections"
          className="flex gap-1 overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-1.5"
        >
          {[
            { id: 'synthesis', label: 'Executive Synthesis' },
            { id: 'valuation', label: 'Valuation & Quant' },
            { id: 'adversarial', label: 'Bull vs. Bear & Forensics' },
            { id: 'thesis', label: `Thesis & Audit Log (${theses?.checkpoints.length ?? 0})` },
          ].map((tab) => (
            <Tabs.Trigger
              key={tab.id}
              value={tab.id}
              className={cn(
                'min-h-[42px] shrink-0 rounded-lg px-3.5 text-xs font-semibold transition-colors',
                activeTab === tab.id
                  ? 'bg-[var(--accent-primary)] text-[var(--accent-primary-ink)]'
                  : 'text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]',
              )}
            >
              {tab.label}
            </Tabs.Trigger>
          ))}
        </Tabs.List>

        <Tabs.Content value="synthesis">
          <SynthesisTab
            dossier={dossier}
            liveValuation={liveValuation}
            selectedHorizon={selectedHorizon}
            onSelectHorizon={setSelectedHorizon}
            onOpenEvidence={onOpenEvidence}
          />
        </Tabs.Content>

        <Tabs.Content value="valuation">
          <ValuationTab
            dossier={dossier}
            liveValuation={liveValuation}
            assumptions={assumptions}
            recalcMs={recalcMs}
            recalcBusy={recalcBusy}
            onUpdateAssumptions={(next) => triggerRecalculate(dossier.ticker, next)}
          />
        </Tabs.Content>

        <Tabs.Content value="adversarial">
          <AdversarialTab dossier={dossier} onOpenEvidence={onOpenEvidence} />
        </Tabs.Content>

        <Tabs.Content value="thesis">
          <ThesisTab
            ticker={dossier.ticker}
            theses={theses}
            onOpenThesisDialog={onOpenThesisDialog}
          />
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
}