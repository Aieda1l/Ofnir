import * as Tooltip from '@radix-ui/react-tooltip';
import {
  Briefcase,
  Compass,
  FlaskConical,
  Menu,
  Moon,
  Search,
  Sun,
  TrendingUp,
  X,
} from 'lucide-react';
import { MotionConfig, motion } from 'motion/react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Toaster, toast } from 'sonner';
import { CommandPalette, type WorkspaceView } from './components/CommandPalette';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { INITIAL_PIPELINE_STAGES } from './components/PipelineProgress';
import { RiskGatePill, TierBadge } from './components/StatusBadge';
import { ThesisDialog } from './components/ThesisDialog';
import {
  analyzeTickerStream,
  createThesis,
  deleteHolding,
  evaluatePortfolio,
  fetchDossier,
  fetchHealth,
  fetchPortfolio,
  fetchTheses,
  fetchValidationOverview,
  fetchWatchlist,
  runDiscovery,
  runValidation,
  upsertHolding,
} from './lib/api';
import { cn, formatCurrency, formatPercent } from './lib/format';
import { ThemeProvider, useTheme } from './lib/theme';
import type {
  BusinessModelType,
  CalibrationOverviewResponse,
  DiscoveryRunResult,
  DossierPayload,
  HealthResponse,
  PipelineStageState,
  PortfolioResponse,
  ThesisCreateRequest,
  ThesisListResponse,
  ValidationRunResponse,
  WatchlistItem,
} from './lib/types';
import { DiscoveryView } from './views/DiscoveryView';
import { DossierView } from './views/DossierView';
import { PortfolioView } from './views/PortfolioView';
import { ValidationView } from './views/ValidationView';

const NAV_ITEMS: Array<{ id: WorkspaceView; label: string; shortLabel: string; icon: typeof Compass }> = [
  { id: 'discovery', label: 'Discovery Screener', shortLabel: 'Discover', icon: Compass },
  { id: 'dossier', label: 'Equity Dossier', shortLabel: 'Dossier', icon: TrendingUp },
  { id: 'portfolio', label: 'Portfolio Risk', shortLabel: 'Portfolio', icon: Briefcase },
  { id: 'validation', label: 'Validation Lab', shortLabel: 'Validate', icon: FlaskConical },
];

function WorkstationShell() {
  const { theme, toggleTheme } = useTheme();
  const [activeView, setActiveView] = useState<WorkspaceView>('discovery');
  const [mobileRailOpen, setMobileRailOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [watchlist, setWatchlist] = useState<WatchlistItem[]>([]);

  const [discovery, setDiscovery] = useState<DiscoveryRunResult | null>(null);
  const [discoveryLoading, setDiscoveryLoading] = useState(false);
  const [discoveryError, setDiscoveryError] = useState<string | null>(null);

  const [selectedTicker, setSelectedTicker] = useState<string | null>(null);
  const [dossier, setDossier] = useState<DossierPayload | null>(null);
  const [dossierError, setDossierError] = useState<string | null>(null);
  const [analyzingTicker, setAnalyzingTicker] = useState<string | null>(null);
  const [pipelineStages, setPipelineStages] = useState<PipelineStageState[]>(INITIAL_PIPELINE_STAGES);
  const [theses, setTheses] = useState<ThesisListResponse | null>(null);
  const [thesisDialogOpen, setThesisDialogOpen] = useState(false);

  const [evidenceOpen, setEvidenceOpen] = useState(false);
  const [evidenceRecordId, setEvidenceRecordId] = useState<string | null>(null);
  const [evidenceQuery, setEvidenceQuery] = useState('');

  const [portfolio, setPortfolio] = useState<PortfolioResponse | null>(null);
  const [portfolioLoading, setPortfolioLoading] = useState(false);
  const [portfolioError, setPortfolioError] = useState<string | null>(null);

  const [validationRun, setValidationRun] = useState<ValidationRunResponse | null>(null);
  const [validationOverview, setValidationOverview] = useState<CalibrationOverviewResponse | null>(null);
  const [validationLoading, setValidationLoading] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const streamAbortRef = useRef<AbortController | null>(null);

  const refreshWatchlistAndHealth = useCallback(async () => {
    try {
      const [h, w] = await Promise.all([fetchHealth(), fetchWatchlist()]);
      setHealth(h);
      setWatchlist(w);
    } catch {
      // backend errors surfaced via active view banners
    }
  }, []);

  const loadDiscovery = useCallback(async (forceRefresh = false) => {
    setDiscoveryLoading(true);
    setDiscoveryError(null);
    try {
      const res = forceRefresh ? await runDiscovery({ force_refresh: true }) : await runDiscovery();
      setDiscovery(res);
    } catch (err) {
      setDiscoveryError(err instanceof Error ? err.message : 'Unable to run discovery screen.');
    } finally {
      setDiscoveryLoading(false);
    }
  }, []);

  const loadPortfolio = useCallback(async (cashUsd?: number) => {
    setPortfolioLoading(true);
    setPortfolioError(null);
    try {
      const res =
        typeof cashUsd === 'number'
          ? await evaluatePortfolio({ cash_usd: cashUsd, candidate_tickers: [] })
          : await fetchPortfolio();
      setPortfolio(res);
    } catch (err) {
      setPortfolioError(err instanceof Error ? err.message : 'Unable to evaluate portfolio.');
    } finally {
      setPortfolioLoading(false);
    }
  }, []);

  const loadValidationOverview = useCallback(async () => {
    setValidationLoading(true);
    setValidationError(null);
    try {
      const ov = await fetchValidationOverview();
      setValidationOverview(ov);
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Unable to load validation ledger.');
    } finally {
      setValidationLoading(false);
    }
  }, []);

  const handleRunValidation = useCallback(async () => {
    setValidationLoading(true);
    setValidationError(null);
    try {
      const res = await runValidation({ persist_to_ledger: true });
      setValidationRun(res);
      const ov = await fetchValidationOverview();
      setValidationOverview(ov);
      toast.success('Walk-forward validation completed across 6 strategies.');
    } catch (err) {
      setValidationError(err instanceof Error ? err.message : 'Validation run failed.');
    } finally {
      setValidationLoading(false);
    }
  }, []);

  const openTicker = useCallback(
    async (ticker: string, forceAnalyze = false) => {
      const sym = ticker.trim().toUpperCase();
      if (!sym) return;
      setSelectedTicker(sym);
      setActiveView('dossier');
      setMobileRailOpen(false);
      setDossierError(null);

      if (!forceAnalyze) {
        try {
          const cached = await fetchDossier(sym);
          setDossier(cached);
          const th = await fetchTheses(sym);
          setTheses(th);
          return;
        } catch {
          // fall through to live SSE analysis if not yet cached
        }
      }

      streamAbortRef.current?.abort();
      const controller = new AbortController();
      streamAbortRef.current = controller;
      setAnalyzingTicker(sym);
      setPipelineStages(INITIAL_PIPELINE_STAGES.map((s) => ({ ...s, status: 'pending' })));

      try {
        const result = await analyzeTickerStream(
          sym,
          { force_refresh: forceAnalyze },
          (ev) => {
            const stageName = String(ev.data.stage ?? '');
            if (ev.event === 'stage_start') {
              setPipelineStages((prev) =>
                prev.map((s) =>
                  s.stage === stageName
                    ? {
                        ...s,
                        status: 'running',
                        label: String(ev.data.label ?? s.label),
                      }
                    : s,
                ),
              );
            } else if (ev.event === 'stage_complete') {
              const metaParts: string[] = [];
              if (typeof ev.data.cache_hits === 'number') {
                metaParts.push(`${ev.data.cache_hits}/${ev.data.providers ?? ''} cache hits`);
              }
              if (typeof ev.data.status === 'string') {
                metaParts.push(`Risk Gate: ${ev.data.status}`);
              }
              if (typeof ev.data.verified_count === 'number') {
                metaParts.push(`${ev.data.verified_count}/${ev.data.total_claims ?? ''} claims verified`);
              }
              setPipelineStages((prev) =>
                prev.map((s) =>
                  s.stage === stageName
                    ? {
                        ...s,
                        status: 'complete',
                        elapsedMs: Number(ev.data.elapsed_ms ?? 0),
                        meta: metaParts.join(' · ') || undefined,
                      }
                    : s,
                ),
              );
            }
          },
          controller.signal,
        );
        setDossier(result);
        setAnalyzingTicker(null);
        const [th] = await Promise.all([fetchTheses(sym), refreshWatchlistAndHealth()]);
        setTheses(th);
        toast.success(`${sym} dossier ready — Risk Gate: ${result.risk_gate.status}`);
      } catch (err) {
        if ((err as Error).name === 'AbortError') return;
        setAnalyzingTicker(null);
        const msg = err instanceof Error ? err.message : `Failed to analyze ${sym}.`;
        setDossierError(msg);
        toast.error(msg);
      }
    },
    [refreshWatchlistAndHealth],
  );

  useEffect(() => {
    void refreshWatchlistAndHealth();
    void loadDiscovery(false);
    return () => streamAbortRef.current?.abort();
  }, [refreshWatchlistAndHealth, loadDiscovery]);

  useEffect(() => {
    if (activeView === 'portfolio' && !portfolio && !portfolioLoading) {
      void loadPortfolio();
    }
    if (activeView === 'validation' && !validationOverview && !validationLoading) {
      void loadValidationOverview();
    }
  }, [
    activeView,
    portfolio,
    portfolioLoading,
    loadPortfolio,
    validationOverview,
    validationLoading,
    loadValidationOverview,
  ]);

  const handleOpenEvidence = useCallback((cacheRecordId: string, query?: string) => {
    setEvidenceRecordId(cacheRecordId);
    setEvidenceQuery(query ?? '');
    setEvidenceOpen(true);
  }, []);

  const handleSaveThesis = useCallback(
    async (payload: ThesisCreateRequest) => {
      if (!dossier) return;
      const saved = await createThesis(dossier.ticker, payload);
      const updated = await fetchTheses(dossier.ticker);
      setTheses(updated);
      toast.success(`Saved ${dossier.ticker} thesis checkpoint v${saved.version} (${saved.stance}).`);
    },
    [dossier],
  );

  const handleAddHolding = useCallback(
    async (payload: {
      ticker: string;
      shares: number;
      avg_cost: number;
      sector: string;
      business_model: BusinessModelType;
    }) => {
      await upsertHolding(payload);
      await loadPortfolio();
      toast.success(`Updated ${payload.ticker} holding.`);
    },
    [loadPortfolio],
  );

  const handleRemoveHolding = useCallback(
    async (ticker: string) => {
      await deleteHolding(ticker);
      await loadPortfolio();
      toast.success(`Removed ${ticker} from portfolio.`);
    },
    [loadPortfolio],
  );

  const railContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-[var(--border-hairline)] px-4 py-3.5">
        <div>
          <span className="font-mono text-base font-bold tracking-tight text-[var(--ink-primary)]">
            OFNIR
          </span>
          <span className="ml-1.5 rounded bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--ink-muted)]">
            Desk
          </span>
        </div>
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
          className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </div>

      <div className="p-3">
        <button
          type="button"
          onClick={() => setPaletteOpen(true)}
          className="flex min-h-[42px] w-full items-center justify-between rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-xs text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
        >
          <span className="inline-flex items-center gap-2">
            <Search className="h-3.5 w-3.5" aria-hidden="true" />
            Analyze ticker…
          </span>
          <kbd className="rounded border border-[var(--border-hairline)] bg-[var(--surface-card)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--ink-muted)]">
            Ctrl+K
          </kbd>
        </button>
      </div>

      <nav aria-label="Primary workspaces" className="space-y-1 px-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeView === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                setActiveView(item.id);
                setMobileRailOpen(false);
              }}
              className={cn(
                'flex min-h-[42px] w-full items-center gap-2.5 rounded-lg px-3 text-xs font-semibold transition-colors',
                active
                  ? 'bg-[var(--accent-primary)] text-[var(--accent-primary-ink)]'
                  : 'text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]',
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="mt-4 flex-1 overflow-y-auto border-t border-[var(--border-hairline)] px-3 py-3">
        <p className="px-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
          Watchlist ({watchlist.length})
        </p>
        <ul className="mt-2 space-y-1">
          {watchlist.map((item) => (
            <li key={item.ticker}>
              <button
                type="button"
                onClick={() => void openTicker(item.ticker, !item.has_dossier)}
                className={cn(
                  'flex min-h-[44px] w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left transition-colors',
                  selectedTicker === item.ticker && activeView === 'dossier'
                    ? 'bg-[var(--accent-blue-soft)] text-[var(--ink-primary)]'
                    : 'hover:bg-[var(--surface-subtle)]',
                )}
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-xs font-bold text-[var(--ink-primary)]">
                      {item.ticker}
                    </span>
                    {item.latest_price !== null && (
                      <span className="text-[11px] text-[var(--ink-secondary)] tabular-nums">
                        {formatCurrency(item.latest_price, 2)}
                      </span>
                    )}
                  </div>
                  {item.company_name && item.company_name !== item.ticker && (<p className="truncate text-[11px] text-[var(--ink-muted)]">{item.company_name}</p>)}
                </div>
                <div className="flex shrink-0 flex-col items-end gap-0.5">
                  {item.has_dossier ? (<RiskGatePill status={item.risk_gate_status} className="px-1.5 py-0 text-[10px]" />) : (<TierBadge label="Unanalyzed" tone="neutral" />)}
                  {item.margin_of_safety_base !== null && (
                    <span className="text-[10px] text-[var(--ink-muted)] tabular-nums">
                      MoS {formatPercent(item.margin_of_safety_base, 0, true)}
                    </span>
                  )}
                </div>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="border-t border-[var(--border-hairline)] px-4 py-2.5 text-[11px] text-[var(--ink-muted)]">
        {health ? (
          <div className="flex items-center justify-between gap-2 tabular-nums">
            <span>{health.offline_fixture_mode ? 'Offline Fixture Mode' : 'Live Providers'}</span>
            <span>DB v{health.schema_version}</span>
          </div>
        ) : (
          <span>Connecting to backend…</span>
        )}
      </div>
    </div>
  );

  return (
    <MotionConfig reducedMotion="user">
      <Tooltip.Provider delayDuration={200}>
        <div className="min-h-dvh bg-[var(--surface-canvas)] text-[var(--ink-primary)]">
          <a href="#main-content" className="skip-link">
            Skip to main content
          </a>

          <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[var(--border-hairline)] bg-[var(--surface-card)] px-3 py-2 lg:hidden">
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Open navigation drawer"
                onClick={() => setMobileRailOpen(true)}
                className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--ink-primary)]"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
              <span className="font-mono text-sm font-bold tracking-tight">OFNIR</span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Open quick ticker search"
                onClick={() => setPaletteOpen(true)}
                className="inline-flex h-11 items-center gap-1.5 rounded-lg border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-3 text-xs font-medium text-[var(--ink-primary)]"
              >
                <Search className="h-4 w-4" aria-hidden="true" />
                <span>Search</span>
              </button>
              <button
                type="button"
                onClick={toggleTheme}
                aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                className="inline-flex h-11 w-11 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--ink-primary)]"
              >
                {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
            </div>
          </header>

          {mobileRailOpen && (
            <div className="fixed inset-0 z-50 flex lg:hidden">
              <div
                className="fixed inset-0 bg-slate-950/50"
                onClick={() => setMobileRailOpen(false)}
                aria-hidden="true"
              />
              <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-[var(--border-strong)] bg-[var(--surface-card)] shadow-2xl">
                <button
                  type="button"
                  aria-label="Close navigation drawer"
                  onClick={() => setMobileRailOpen(false)}
                  className="absolute right-2 top-2.5 inline-flex h-10 w-10 items-center justify-center rounded-lg text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
                >
                  <X className="h-4 w-4" aria-hidden="true" />
                </button>
                {railContent}
              </aside>
            </div>
          )}

          <div className="mx-auto flex max-w-[1600px]">
            <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 border-r border-[var(--border-hairline)] bg-[var(--surface-card)] lg:block">
              {railContent}
            </aside>

            <main id="main-content" className="min-w-0 flex-1 px-3 py-4 pb-24 sm:px-6 lg:py-6 lg:pb-8">
              <motion.div
                key={activeView}
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.16 }}
              >
                {activeView === 'discovery' && (
                  <DiscoveryView
                    data={discovery}
                    loading={discoveryLoading}
                    error={discoveryError}
                    onRunDiscovery={(force) => void loadDiscovery(force)}
                    onOpenTicker={(sym, force) => void openTicker(sym, force)}
                  />
                )}

                {activeView === 'dossier' && (
                  <DossierView
                    dossier={dossier}
                    theses={theses}
                    analyzingTicker={analyzingTicker}
                    pipelineStages={pipelineStages}
                    error={dossierError}
                    onRefreshTicker={(sym) => void openTicker(sym, true)}
                    onOpenEvidence={handleOpenEvidence}
                    onOpenThesisDialog={() => setThesisDialogOpen(true)}
                    onRetry={() => {
                      if (selectedTicker) void openTicker(selectedTicker, true);
                    }}
                    onOpenDiscovery={() => setActiveView('discovery')}
                  />
                )}

                {activeView === 'portfolio' && (
                  <PortfolioView
                    data={portfolio}
                    loading={portfolioLoading}
                    error={portfolioError}
                    onRefresh={(cash) => void loadPortfolio(cash)}
                    onAddHolding={handleAddHolding}
                    onRemoveHolding={handleRemoveHolding}
                    onOpenTicker={(sym) => void openTicker(sym, false)}
                  />
                )}

                {activeView === 'validation' && (
                  <ValidationView
                    runResult={validationRun}
                    overview={validationOverview}
                    loading={validationLoading}
                    error={validationError}
                    onRunValidation={() => void handleRunValidation()}
                    onRefreshOverview={() => void loadValidationOverview()}
                  />
                )}
              </motion.div>
            </main>
          </div>

          <nav
            aria-label="Mobile workspace navigation"
            className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-4 border-t border-[var(--border-hairline)] bg-[var(--surface-card)] lg:hidden"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveView(item.id)}
                  className={cn(
                    'flex min-h-[54px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium',
                    active ? 'text-[var(--accent-blue)] font-semibold' : 'text-[var(--ink-secondary)]',
                  )}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.shortLabel}</span>
                </button>
              );
            })}
          </nav>

          <CommandPalette
            open={paletteOpen}
            onOpenChange={setPaletteOpen}
            watchlist={watchlist}
            fixtureTickers={health?.available_fixture_tickers ?? []}
            onSelectTicker={(sym, force) => void openTicker(sym, force)}
            onNavigate={setActiveView}
          />

          <EvidenceDrawer
            open={evidenceOpen}
            cacheRecordId={evidenceRecordId}
            initialQuery={evidenceQuery}
            onOpenChange={setEvidenceOpen}
          />

          {dossier && (
            <ThesisDialog
              open={thesisDialogOpen}
              ticker={dossier.ticker}
              runId={dossier.run_id}
              riskGateStatus={dossier.risk_gate.status}
              onOpenChange={setThesisDialogOpen}
              onSubmit={handleSaveThesis}
            />
          )}

          <Toaster
            position="bottom-right"
            theme={theme}
            visibleToasts={1}
            duration={2800}
            offset={{ bottom: 84, right: 16 }}
            mobileOffset={{ bottom: 84, right: 12, left: 12 }}
            closeButton
            toastOptions={{
              style: {
                background: 'var(--surface-card)',
                color: 'var(--ink-primary)',
                border: '1px solid var(--border-strong)',
              },
            }}
          />
        </div>
      </Tooltip.Provider>
    </MotionConfig>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <WorkstationShell />
    </ThemeProvider>
  );
}

export default App;