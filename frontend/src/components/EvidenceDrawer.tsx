import * as Dialog from '@radix-ui/react-dialog';
import { AlertCircle, Clock, Database, FileText, Loader2, Search, X } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { fetchEvidence } from '../lib/api';
import { formatDate } from '../lib/format';
import type { EvidenceResponse } from '../lib/types';

interface EvidenceDrawerProps {
  open: boolean;
  cacheRecordId: string | null;
  initialQuery?: string;
  onOpenChange: (open: boolean) => void;
  /** Optional preloaded evidence (used in Storybook/unit tests). */
  preloadedEvidence?: EvidenceResponse | null;
}

export function EvidenceDrawer({
  open,
  cacheRecordId,
  initialQuery = '',
  onOpenChange,
  preloadedEvidence = null,
}: EvidenceDrawerProps) {
  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<EvidenceResponse | null>(preloadedEvidence);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showRaw, setShowRaw] = useState(false);

  const loadEvidence = useCallback(
    async (recordId: string, q: string) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchEvidence(recordId, q.trim() || undefined);
        setData(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Unable to load cached evidence.');
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery, cacheRecordId]);

  useEffect(() => {
    if (preloadedEvidence) {
      setData(preloadedEvidence);
      setError(null);
      setLoading(false);
      return;
    }
    if (open && cacheRecordId) {
      void loadEvidence(cacheRecordId, initialQuery);
    }
  }, [open, cacheRecordId, initialQuery, loadEvidence, preloadedEvidence]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (cacheRecordId && !preloadedEvidence) {
      void loadEvidence(cacheRecordId, query);
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-slate-950/45 backdrop-blur-[1px]" />
        <Dialog.Content
          data-testid="evidence-drawer"
          className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-[var(--border-strong)] bg-[var(--surface-card)] text-[var(--ink-primary)] shadow-2xl"
        >
          <div className="flex items-start justify-between gap-3 border-b border-[var(--border-hairline)] px-5 py-4">
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                Source Provenance Inspector
              </p>
              <Dialog.Title className="mt-0.5 truncate text-base font-semibold text-[var(--ink-primary)]">
                {data ? `${data.ticker} · ${data.provider.toUpperCase()} (${data.record_type})` : 'Cached Evidence'}
              </Dialog.Title>
              <Dialog.Description className="mt-0.5 truncate text-xs text-[var(--ink-secondary)] tabular-nums">
                Record ID: {cacheRecordId ?? '—'}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close evidence drawer"
                className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)] hover:text-[var(--ink-primary)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <div className="flex-1 overflow-y-auto px-5 py-4">
            <form onSubmit={handleSearch} className="mb-4 flex gap-2">
              <label htmlFor="evidence-search-input" className="sr-only">
                Search cached filing excerpts
              </label>
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--ink-muted)]"
                  aria-hidden="true"
                />
                <input
                  id="evidence-search-input"
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Filter excerpts via SQLite FTS5…"
                  className="min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] py-2 pl-9 pr-3 text-sm text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                />
              </div>
              <button
                type="submit"
                className="min-h-[42px] rounded-lg bg-[var(--accent-primary)] px-3.5 text-xs font-semibold text-[var(--accent-primary-ink)] hover:opacity-90"
              >
                Search
              </button>
            </form>

            {loading && (
              <div className="flex items-center gap-2 rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-4 text-sm text-[var(--ink-secondary)]">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Loading cached provenance record…
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2.5 rounded-lg border border-[var(--semantic-bear-border)] bg-[var(--semantic-bear-soft)] p-4 text-sm text-[var(--semantic-bear)]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Evidence record unavailable</p>
                  <p className="mt-0.5 text-xs">{error}</p>
                </div>
              </div>
            )}

            {!loading && !error && data && (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-2.5 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3.5 text-xs">
                  <div>
                    <span className="block text-[11px] font-medium text-[var(--ink-muted)]">Provider</span>
                    <span className="font-semibold text-[var(--ink-primary)]">{data.provider}</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-[var(--ink-muted)]">As-Of Date</span>
                    <span className="font-semibold tabular-nums">{formatDate(data.as_of_date)}</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-[var(--ink-muted)]">Filed At</span>
                    <span className="font-semibold tabular-nums">{formatDate(data.filed_at)}</span>
                  </div>
                  <div>
                    <span className="block text-[11px] font-medium text-[var(--ink-muted)]">Retrieved</span>
                    <span className="inline-flex items-center gap-1 font-semibold tabular-nums">
                      <Clock className="h-3 w-3 text-[var(--ink-muted)]" aria-hidden="true" />
                      {formatDate(data.retrieved_at)}
                    </span>
                  </div>
                  <div className="col-span-2">
                    <span className="block text-[11px] font-medium text-[var(--ink-muted)]">
                      Endpoint / Accession
                    </span>
                    <span className="break-all font-mono text-[11px] text-[var(--ink-primary)]">
                      {data.endpoint_or_accession}
                    </span>
                  </div>
                </div>

                <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-3.5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                    Record Summary
                  </p>
                  <p className="mt-1.5 text-sm leading-relaxed text-[var(--ink-primary)]">
                    {data.summary_text}
                  </p>
                </div>

                {data.chunks.length > 0 && (
                  <div className="space-y-2.5">
                    <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                      <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                      Cached Filing Excerpts ({data.chunks.length})
                    </h3>
                    {data.chunks.map((chunk) => (
                      <article
                        key={`${chunk.form_type}-${chunk.section_title}-${chunk.chunk_index}`}
                        className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <span className="font-semibold text-[var(--ink-primary)]">
                            {chunk.form_type} · {chunk.section_title}
                          </span>
                          <span className="text-[var(--ink-muted)] tabular-nums">
                            Filed {formatDate(chunk.filed_at)} · Chunk #{chunk.chunk_index}
                          </span>
                        </div>
                        <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-[var(--ink-secondary)]">
                          {chunk.highlighted_snippet || chunk.content}
                        </p>
                      </article>
                    ))}
                  </div>
                )}

                {data.raw_preview && (
                  <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3.5">
                    <button
                      type="button"
                      onClick={() => setShowRaw((prev) => !prev)}
                      className="flex w-full items-center justify-between text-xs font-semibold text-[var(--ink-primary)]"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Database className="h-3.5 w-3.5" aria-hidden="true" />
                        Raw Cached Payload Preview
                      </span>
                      <span className="text-[var(--accent-blue)]">{showRaw ? 'Hide' : 'Expand'}</span>
                    </button>
                    {showRaw && (
                      <pre className="mt-2.5 max-h-64 overflow-auto rounded-lg bg-[var(--surface-canvas)] p-3 text-[11px] text-[var(--ink-secondary)] tabular-nums">
                        {JSON.stringify(data.raw_preview, null, 2)}
                      </pre>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}