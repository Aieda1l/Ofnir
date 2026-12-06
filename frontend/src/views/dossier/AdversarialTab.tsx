import { AlertTriangle, FileSearch, Scale, ShieldAlert } from 'lucide-react';
import { useMemo } from 'react';
import { TierBadge, VerificationPill } from '../../components/StatusBadge';
import { formatNumber, formatPercent, humanizeToken } from '../../lib/format';
import type {
  ClaimVerificationResult,
  DossierPayload,
  StructuredClaim,
} from '../../lib/types';

interface AdversarialTabProps {
  dossier: DossierPayload;
  onOpenEvidence: (cacheRecordId: string, query?: string) => void;
}

export function AdversarialTab({ dossier, onOpenEvidence }: AdversarialTabProps) {
  const { quant, qualitative } = dossier;

  const verificationByClaimId = useMemo(() => {
    const map = new Map<string, ClaimVerificationResult>();
    for (const row of qualitative.verification.claim_results) {
      map.set(row.claim_id, row);
    }
    return map;
  }, [qualitative]);

  const renderClaimCard = (claim: StructuredClaim) => {
    const check = verificationByClaimId.get(claim.claim_id);
    return (
      <div
        key={claim.claim_id}
        className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <VerificationPill status={check?.status ?? 'unverified'} />
            <TierBadge label={humanizeToken(claim.category)} />
          </div>
          {claim.cache_record_id && (
            <button
              type="button"
              onClick={() => onOpenEvidence(claim.cache_record_id, claim.filing_section || undefined)}
              className="inline-flex min-h-[34px] items-center gap-1 rounded-md border border-[var(--border-strong)] bg-[var(--surface-card)] px-2.5 text-[11px] font-medium text-[var(--accent-blue)] hover:bg-[var(--accent-blue-soft)]"
            >
              <FileSearch className="h-3 w-3" aria-hidden="true" />
              <span>{claim.filing_section || 'Filing Source'}</span>
            </button>
          )}
        </div>
        <p className="mt-2 text-xs leading-relaxed text-[var(--ink-primary)]">{claim.statement}</p>
        {claim.supporting_evidence.length > 0 && (
          <p className="mt-1.5 text-[11px] text-[var(--ink-secondary)]">
            <span className="font-semibold">Evidence: </span>
            {claim.supporting_evidence.join(' · ')}
          </p>
        )}
        {check && check.issues.length > 0 && (
          <p className="mt-1 text-[11px] font-medium text-[var(--semantic-bear)]">
            Issues: {check.issues.join('; ')}
          </p>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {(qualitative.prompt_injection_warnings.length > 0 ||
        qualitative.synthesis_warnings.length > 0) && (
        <div className="rounded-xl border border-[var(--semantic-caution-border)] bg-[var(--semantic-caution-soft)] p-3.5 text-xs">
          <p className="flex items-center gap-1.5 font-semibold text-[var(--semantic-caution)]">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            Verification &amp; Security Notices
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-[var(--ink-primary)]">
            {qualitative.prompt_injection_warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
            {qualitative.synthesis_warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="min-w-0 rounded-xl border border-[var(--semantic-bull-border)] bg-[var(--surface-card)] p-4">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--semantic-bull)]">
                Independent Bull Case
              </span>
              <h2 className="mt-0.5 text-sm font-semibold text-[var(--ink-primary)]">
                {qualitative.bull_case.headline}
              </h2>
            </div>
            <Scale className="h-4 w-4 text-[var(--semantic-bull)]" aria-hidden="true" />
          </div>
          <p className="mt-3 text-xs leading-relaxed text-[var(--ink-secondary)]">
            {qualitative.bull_case.thesis_summary}
          </p>
          <div className="mt-3 space-y-2.5">{qualitative.bull_case.claims.map(renderClaimCard)}</div>
        </section>

        <section className="min-w-0 rounded-xl border border-[var(--semantic-bear-border)] bg-[var(--surface-card)] p-4">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-3">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--semantic-bear)]">
                Independent Bear Case
              </span>
              <h2 className="mt-0.5 text-sm font-semibold text-[var(--ink-primary)]">
                {qualitative.bear_case.headline}
              </h2>
            </div>
            <ShieldAlert className="h-4 w-4 text-[var(--semantic-bear)]" aria-hidden="true" />
          </div>
          <p className="mt-3 text-xs leading-relaxed text-[var(--ink-secondary)]">
            {qualitative.bear_case.thesis_summary}
          </p>
          <div className="mt-3 space-y-2.5">{qualitative.bear_case.claims.map(renderClaimCard)}</div>
        </section>
      </div>

      <section className="min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--surface-card)] p-4">
        <h2 className="text-sm font-semibold text-[var(--ink-primary)]">
          Forensic Accounting Scores &amp; Specialist Findings
        </h2>
        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs">
            <span className="text-[var(--ink-muted)]">Piotroski F-Score</span>
            <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)] tabular-nums">
              {quant.forensics.piotroski_f_score !== null
                ? `${quant.forensics.piotroski_f_score} / 9`
                : '—'}
            </p>
          </div>
          <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs">
            <span className="text-[var(--ink-muted)]">Altman Z-Score</span>
            <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatNumber(quant.forensics.altman_z_score, 2)}
            </p>
            <span className="text-[11px] text-[var(--ink-secondary)]">
              {humanizeToken(quant.forensics.altman_zone)}
            </span>
          </div>
          <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs">
            <span className="text-[var(--ink-muted)]">Beneish M-Score</span>
            <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatNumber(quant.forensics.beneish_m_score, 2)}
            </p>
            <span className="text-[11px] text-[var(--ink-secondary)]">
              {quant.forensics.beneish_manipulation_flag ? 'Flagged' : 'Clean'}
            </span>
          </div>
          <div className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3 text-xs">
            <span className="text-[var(--ink-muted)]">Sloan Accruals</span>
            <p className="mt-1 text-lg font-semibold text-[var(--ink-primary)] tabular-nums">
              {formatPercent(quant.forensics.sloan_accruals_ratio, 1)}
            </p>
          </div>
        </div>

        <div className="mt-4 grid gap-3 lg:grid-cols-3">
          {qualitative.specialists.map((spec) => (
            <article
              key={spec.role}
              className="rounded-lg border border-[var(--border-hairline)] bg-[var(--surface-subtle)] p-3.5"
            >
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--ink-muted)]">
                {humanizeToken(spec.role)}
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-[var(--ink-primary)]">{spec.summary}</p>
              {spec.claims.length > 0 && (
                <div className="mt-2.5 space-y-2">{spec.claims.slice(0, 2).map(renderClaimCard)}</div>
              )}
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}