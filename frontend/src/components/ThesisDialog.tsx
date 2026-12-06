import * as Dialog from '@radix-ui/react-dialog';
import { BookmarkPlus, Plus, Trash2, X } from 'lucide-react';
import { useState } from 'react';
import type { ThesisCreateRequest, ThesisStance } from '../lib/types';

interface ThesisDialogProps {
  open: boolean;
  ticker: string;
  runId?: string | null;
  riskGateStatus: string;
  onOpenChange: (open: boolean) => void;
  onSubmit: (payload: ThesisCreateRequest) => Promise<void>;
}

const STANCES: ThesisStance[] = ['Buy', 'Watch', 'Pass / Cash', 'Avoid'];

export function ThesisDialog({
  open,
  ticker,
  runId,
  riskGateStatus,
  onOpenChange,
  onSubmit,
}: ThesisDialogProps) {
  const defaultStance: ThesisStance = riskGateStatus.toUpperCase() === 'VETO' ? 'Avoid' : 'Watch';
  const [stance, setStance] = useState<ThesisStance>(defaultStance);
  const [horizon, setHorizon] = useState<'medium_term' | 'long_term'>('long_term');
  const [notes, setNotes] = useState('');
  const [triggersText, setTriggersText] = useState(
    'ROIC falls below 12% for two consecutive quarters\nNet Debt / EBITDA exceeds 3.0x',
  );
  const [kpis, setKpis] = useState([
    { name: 'ROIC Floor', metric_key: 'roic', operator: '>=', target_value: '0.15' },
    { name: 'Operating Margin', metric_key: 'operating_margin', operator: '>=', target_value: '0.20' },
  ]);
  const [catalysts, setCatalysts] = useState([
    { label: 'Sustained FCF conversion > 90%', probability: '65', horizon: '12m' },
  ]);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const triggers = triggersText
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean);
    if (triggers.length === 0) {
      setFormError('At least one falsifiable invalidation trigger is required.');
      return;
    }
    setFormError(null);
    setSubmitting(true);
    try {
      await onSubmit({
        stance,
        horizon,
        conviction_notes: notes.trim(),
        invalidation_triggers: triggers,
        kpis: kpis
          .filter((k) => k.name.trim())
          .map((k) => ({
            name: k.name.trim(),
            metric_key: k.metric_key || undefined,
            operator: k.operator || '>=',
            target_value: k.target_value !== '' ? Number(k.target_value) : undefined,
          })),
        catalysts: catalysts
          .filter((c) => c.label.trim())
          .map((c) => ({
            label: c.label.trim(),
            probability: Math.max(0, Math.min(1, Number(c.probability) / 100)),
            horizon: c.horizon || '12m',
          })),
        supporting_evidence: [],
        contradictory_evidence: [],
        run_id: runId ?? null,
      });
      onOpenChange(false);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Unable to save thesis checkpoint.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-950/50 backdrop-blur-[1px]" />
        <Dialog.Content
          data-testid="thesis-dialog"
          className="fixed left-1/2 top-1/2 z-50 max-h-[90dvh] w-[min(94vw,40rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-xl border border-[var(--border-strong)] bg-[var(--surface-card)] p-5 text-[var(--ink-primary)] shadow-2xl"
        >
          <div className="flex items-start justify-between gap-3 border-b border-[var(--border-hairline)] pb-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--ink-muted)]">
                Immutable Thesis Journal
              </p>
              <Dialog.Title className="mt-0.5 text-base font-semibold">
                Save Thesis Checkpoint — {ticker}
              </Dialog.Title>
              <Dialog.Description className="mt-0.5 text-xs text-[var(--ink-secondary)]">
                Snapshots are append-only and versioned to prevent hindsight bias.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <button
                type="button"
                aria-label="Close thesis dialog"
                className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-[var(--border-hairline)] text-[var(--ink-secondary)] hover:bg-[var(--surface-subtle)]"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="thesis-stance" className="block text-xs font-semibold text-[var(--ink-secondary)]">
                  Investment Stance
                </label>
                <select
                  id="thesis-stance"
                  value={stance}
                  onChange={(e) => setStance(e.target.value as ThesisStance)}
                  className="mt-1 min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-sm text-[var(--ink-primary)]"
                >
                  {STANCES.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="thesis-horizon" className="block text-xs font-semibold text-[var(--ink-secondary)]">
                  Investment Horizon
                </label>
                <select
                  id="thesis-horizon"
                  value={horizon}
                  onChange={(e) => setHorizon(e.target.value as 'medium_term' | 'long_term')}
                  className="mt-1 min-h-[42px] w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-3 text-sm text-[var(--ink-primary)]"
                >
                  <option value="medium_term">Medium-Term (3–12 months)</option>
                  <option value="long_term">Long-Term (1–10 years)</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="thesis-notes" className="block text-xs font-semibold text-[var(--ink-secondary)]">
                Core Conviction &amp; Rationale
              </label>
              <textarea
                id="thesis-notes"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Summarize why the market is mispricing this business and key evidence…"
                className="mt-1 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] p-2.5 text-sm text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
              />
            </div>

            <div>
              <label htmlFor="thesis-triggers" className="block text-xs font-semibold text-[var(--ink-secondary)]">
                Falsifiable Invalidation Triggers (one per line, required)
              </label>
              <textarea
                id="thesis-triggers"
                rows={3}
                required
                value={triggersText}
                onChange={(e) => setTriggersText(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border-strong)] bg-[var(--surface-canvas)] p-2.5 text-sm text-[var(--ink-primary)]"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[var(--ink-secondary)]">
                  Tracked Operational KPIs
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setKpis((prev) => [
                      ...prev,
                      { name: '', metric_key: 'fcf_margin', operator: '>=', target_value: '0.15' },
                    ])
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-blue)] hover:underline"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add KPI
                </button>
              </div>
              <div className="mt-2 space-y-2">
                {kpis.map((kpi, idx) => (
                  <div key={idx} className="grid grid-cols-12 gap-2">
                    <input
                      type="text"
                      aria-label={`KPI ${idx + 1} name`}
                      value={kpi.name}
                      onChange={(e) =>
                        setKpis((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, name: e.target.value } : row)),
                        )
                      }
                      placeholder="KPI Name"
                      className="col-span-5 min-h-[38px] rounded-md border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2 text-xs"
                    />
                    <select
                      aria-label={`KPI ${idx + 1} metric`}
                      value={kpi.metric_key}
                      onChange={(e) =>
                        setKpis((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, metric_key: e.target.value } : row,
                          ),
                        )
                      }
                      className="col-span-3 min-h-[38px] rounded-md border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2 text-xs"
                    >
                      <option value="roic">ROIC</option>
                      <option value="operating_margin">Op. Margin</option>
                      <option value="fcf_margin">FCF Margin</option>
                      <option value="revenue_growth_1y">Rev Growth</option>
                      <option value="net_debt_to_ebitda">Net Debt/EBITDA</option>
                    </select>
                    <input
                      type="number"
                      step="0.01"
                      aria-label={`KPI ${idx + 1} target`}
                      value={kpi.target_value}
                      onChange={(e) =>
                        setKpis((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, target_value: e.target.value } : row,
                          ),
                        )
                      }
                      className="col-span-3 min-h-[38px] rounded-md border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2 text-xs tabular-nums"
                    />
                    <button
                      type="button"
                      aria-label={`Remove KPI ${idx + 1}`}
                      onClick={() => setKpis((prev) => prev.filter((_, i) => i !== idx))}
                      className="col-span-1 inline-flex items-center justify-center rounded-md border border-[var(--border-hairline)] text-[var(--ink-muted)] hover:text-[var(--semantic-bear)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[var(--ink-secondary)]">
                  Catalyst Probabilities (0–100% for Brier Calibration)
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setCatalysts((prev) => [
                      ...prev,
                      { label: '', probability: '50', horizon: '12m' },
                    ])
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent-blue)] hover:underline"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  Add Catalyst
                </button>
              </div>
              <div className="mt-2 space-y-2">
                {catalysts.map((cat, idx) => (
                  <div key={idx} className="grid grid-cols-12 gap-2">
                    <input
                      type="text"
                      aria-label={`Catalyst ${idx + 1} label`}
                      value={cat.label}
                      onChange={(e) =>
                        setCatalysts((prev) =>
                          prev.map((row, i) => (i === idx ? { ...row, label: e.target.value } : row)),
                        )
                      }
                      placeholder="Catalyst description"
                      className="col-span-8 min-h-[38px] rounded-md border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2 text-xs"
                    />
                    <input
                      type="number"
                      min={0}
                      max={100}
                      aria-label={`Catalyst ${idx + 1} probability percent`}
                      value={cat.probability}
                      onChange={(e) =>
                        setCatalysts((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, probability: e.target.value } : row,
                          ),
                        )
                      }
                      className="col-span-3 min-h-[38px] rounded-md border border-[var(--border-strong)] bg-[var(--surface-canvas)] px-2 text-xs tabular-nums"
                    />
                    <button
                      type="button"
                      aria-label={`Remove Catalyst ${idx + 1}`}
                      onClick={() => setCatalysts((prev) => prev.filter((_, i) => i !== idx))}
                      className="col-span-1 inline-flex items-center justify-center rounded-md border border-[var(--border-hairline)] text-[var(--ink-muted)] hover:text-[var(--semantic-bear)]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {formError && (
              <p role="alert" className="text-xs font-medium text-[var(--semantic-bear)]">
                {formError}
              </p>
            )}

            <div className="flex items-center justify-end gap-2 border-t border-[var(--border-hairline)] pt-4">
              <Dialog.Close asChild>
                <button
                  type="button"
                  className="min-h-[42px] rounded-lg border border-[var(--border-strong)] px-4 text-xs font-semibold text-[var(--ink-primary)] hover:bg-[var(--surface-subtle)]"
                >
                  Cancel
                </button>
              </Dialog.Close>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-[var(--accent-primary)] px-4 text-xs font-semibold text-[var(--accent-primary-ink)] hover:opacity-90 disabled:opacity-50"
              >
                <BookmarkPlus className="h-4 w-4" aria-hidden="true" />
                {submitting ? 'Saving Snapshot…' : 'Commit Checkpoint'}
              </button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}