import * as Dialog from '@radix-ui/react-dialog';
import { Command } from 'cmdk';
import { Briefcase, Compass, FlaskConical, Play, Search, TrendingUp } from 'lucide-react';
import { useEffect, useState } from 'react';
import { formatCurrency, formatPercent } from '../lib/format';
import type { WatchlistItem } from '../lib/types';
import { RiskGatePill } from './StatusBadge';

export type WorkspaceView = 'discovery' | 'dossier' | 'portfolio' | 'validation';

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  watchlist: WatchlistItem[];
  fixtureTickers: string[];
  onSelectTicker: (ticker: string, forceAnalyze?: boolean) => void;
  onNavigate: (view: WorkspaceView) => void;
}

export function CommandPalette({
  open,
  onOpenChange,
  watchlist,
  fixtureTickers,
  onSelectTicker,
  onNavigate,
}: CommandPaletteProps) {
  const [search, setSearch] = useState('');

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onOpenChange]);

  const normalizedQuery = search.trim().toUpperCase().replace(/[^A-Z0-9.-]/g, '');
  const watchlistSet = new Set(watchlist.map((w) => w.ticker.toUpperCase()));
  const extraFixtures = fixtureTickers.filter((t) => !watchlistSet.has(t.toUpperCase()));

  const triggerTicker = (ticker: string, forceAnalyze = false) => {
    onOpenChange(false);
    setSearch('');
    onSelectTicker(ticker.toUpperCase(), forceAnalyze);
  };

  const triggerNav = (view: WorkspaceView) => {
    onOpenChange(false);
    setSearch('');
    onNavigate(view);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-950/50 backdrop-blur-[1px]" />
        <Dialog.Content
          aria-label="Command palette"
          className="fixed left-1/2 top-[12%] z-50 w-[min(92vw,36rem)] -translate-x-1/2 overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-2xl"
        >
          <Dialog.Title className="sr-only">Quick Ticker Lookup and Navigation</Dialog.Title>
          <Dialog.Description className="sr-only">
            Search watchlist tickers, analyze a U.S. equity symbol, or switch workspace views.
          </Dialog.Description>
          <Command label="Command Menu" className="flex flex-col">
            <div className="flex items-center gap-2.5 border-b border-[var(--border-hairline)] px-4 py-3">
              <Search className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
              <Command.Input
                value={search}
                onValueChange={setSearch}
                placeholder="Type a ticker (e.g., MSFT, ACME, VETO) or jump to a workspace…"
                className="w-full bg-transparent text-sm text-[var(--ink-primary)] outline-none placeholder:text-[var(--ink-muted)]"
              />
              <kbd className="hidden rounded border border-[var(--border-strong)] bg-[var(--surface-subtle)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--ink-muted)] sm:inline">
                ESC
              </kbd>
            </div>

            <Command.List className="max-h-80 overflow-y-auto p-2">
              <Command.Empty className="px-3 py-6 text-center text-xs text-[var(--ink-muted)]">
                No cached matches. Press Enter on the Analyze action below to run a fresh dossier.
              </Command.Empty>

              {normalizedQuery.length >= 1 && normalizedQuery.length <= 8 && (
                <Command.Group
                  heading="Live Pipeline Action"
                  className="px-1 py-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]"
                >
                  <Command.Item
                    value={`analyze-${normalizedQuery}`}
                    onSelect={() => triggerTicker(normalizedQuery, true)}
                    className="mt-1 flex cursor-pointer items-center justify-between rounded-lg px-3 py-2.5 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                  >
                    <span className="inline-flex items-center gap-2 font-medium">
                      <Play className="h-4 w-4 text-[var(--accent-blue)]" aria-hidden="true" />
                      Run Full Analysis Pipeline for{' '}
                      <span className="font-mono font-semibold">{normalizedQuery}</span>
                    </span>
                    <span className="text-xs text-[var(--ink-muted)]">SSE Stream</span>
                  </Command.Item>
                </Command.Group>
              )}

              {watchlist.length > 0 && (
                <Command.Group
                  heading="Watchlist & Cached Dossiers"
                  className="px-1 py-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]"
                >
                  {watchlist.map((item) => (
                    <Command.Item
                      key={item.ticker}
                      value={`${item.ticker} ${item.company_name} ${item.sector}`}
                      onSelect={() => triggerTicker(item.ticker, !item.has_dossier)}
                      className="mt-1 flex cursor-pointer items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                    >
                      <div className="min-w-0">
                        <span className="font-mono font-semibold">{item.ticker}</span>
                        <span className="ml-2 truncate text-xs text-[var(--ink-secondary)]">
                          {item.company_name}
                        </span>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        {item.latest_price !== null && (
                          <span className="text-xs text-[var(--ink-secondary)] tabular-nums">
                            {formatCurrency(item.latest_price)}
                          </span>
                        )}
                        {item.margin_of_safety_base !== null && (
                          <span className="hidden text-xs text-[var(--ink-muted)] tabular-nums sm:inline">
                            MoS {formatPercent(item.margin_of_safety_base, 0, true)}
                          </span>
                        )}
                        <RiskGatePill status={item.risk_gate_status} />
                      </div>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              {extraFixtures.length > 0 && (
                <Command.Group
                  heading="Offline Fixture Universe"
                  className="px-1 py-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]"
                >
                  {extraFixtures.map((ticker) => (
                    <Command.Item
                      key={ticker}
                      value={ticker}
                      onSelect={() => triggerTicker(ticker, true)}
                      className="mt-1 flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                    >
                      <span className="font-mono font-semibold">{ticker}</span>
                      <span className="text-xs text-[var(--ink-muted)]">Analyze Fixture</span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              <Command.Group
                heading="Workspaces"
                className="px-1 py-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]"
              >
                <Command.Item
                  value="discovery screen opportunities"
                  onSelect={() => triggerNav('discovery')}
                  className="mt-1 flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                >
                  <Compass className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                  Opportunity Discovery &amp; Screener
                </Command.Item>
                <Command.Item
                  value="dossier equity research"
                  onSelect={() => triggerNav('dossier')}
                  className="mt-1 flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                >
                  <TrendingUp className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                  Active Equity Dossier
                </Command.Item>
                <Command.Item
                  value="portfolio holdings risk allocation"
                  onSelect={() => triggerNav('portfolio')}
                  className="mt-1 flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                >
                  <Briefcase className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                  Portfolio Intelligence &amp; Stress Tests
                </Command.Item>
                <Command.Item
                  value="validation lab backtest calibration brier"
                  onSelect={() => triggerNav('validation')}
                  className="mt-1 flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm text-[var(--ink-primary)] aria-selected:bg-[var(--surface-subtle)]"
                >
                  <FlaskConical className="h-4 w-4 text-[var(--ink-muted)]" aria-hidden="true" />
                  Validation Lab &amp; Brier Calibration
                </Command.Item>
              </Command.Group>
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}