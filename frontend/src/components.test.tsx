import * as Tooltip from '@radix-ui/react-tooltip';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { EvidenceDrawer } from './components/EvidenceDrawer';
import { RiskGateBanner } from './components/RiskGateBanner';
import { VerificationPill } from './components/StatusBadge';
import { formatCompactCurrency, formatCurrency, formatMultiple, formatPercent, humanizeToken } from './lib/format';
import type { EvidenceResponse, RiskGateResult } from './lib/types';

describe('format utilities', () => {
  it('formats currency, compact currency, percentages, and multiples without fabricating zeros', () => {
    expect(formatCurrency(145.5)).toBe('$145.50');
    expect(formatCurrency(null)).toBe('—');
    expect(formatCompactCurrency(14_500_000_000)).toBe('$14.50B');
    expect(formatCompactCurrency(-250_000_000)).toBe('-$250.0M');
    expect(formatPercent(0.245, 1, true)).toBe('+24.5%');
    expect(formatPercent(undefined)).toBe('—');
    expect(formatMultiple(12.34, 1)).toBe('12.3x');
    expect(humanizeToken('qvm_with_risk_gate')).toBe('QVM With Risk Gate');
    expect(humanizeToken('dcf_and_normalized_ebit_blend')).toBe('DCF And Normalized EBIT Blend');
  });
});

describe('RiskGateBanner', () => {
  it('renders dominant non-overridable VETO alert and invokes evidence callback', () => {
    const onInspect = vi.fn();
    const vetoGate: RiskGateResult = {
      ticker: 'VETO',
      status: 'VETO',
      is_overridable: false,
      veto_count: 1,
      caution_count: 0,
      missing_required_inputs: [],
      summary: 'Going concern warning detected.',
      flags: [
        {
          code: 'GOING_CONCERN',
          severity: 'VETO',
          title: 'Going Concern Language',
          detail: 'Auditor flagged substantial doubt.',
          metric_value: null,
          threshold: null,
          cache_record_id: 'rec_veto_1',
          filing_section: '10-K Note 2',
        },
      ],
    };

    render(<RiskGateBanner riskGate={vetoGate} onInspectEvidence={onInspect} />);
    const alert = screen.getByRole('alert');
    expect(alert).toHaveAttribute('data-risk-status', 'VETO');
    expect(screen.getByText(/NON-OVERRIDABLE/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /10-K Note 2/i }));
    expect(onInspect).toHaveBeenCalledWith('rec_veto_1', '10-K Note 2');
  });

  it('renders INSUFFICIENT_DATA with explicit missing required inputs', () => {
    const insufficientGate: RiskGateResult = {
      ticker: 'MISS',
      status: 'INSUFFICIENT_DATA',
      is_overridable: false,
      veto_count: 0,
      caution_count: 0,
      missing_required_inputs: ['operating_cash_flow', 'total_debt'],
      summary: 'Cannot clear risk gate without core solvency fields.',
      flags: [],
    };

    render(<RiskGateBanner riskGate={insufficientGate} />);
    expect(screen.getByText(/INSUFFICIENT DATA/i)).toBeInTheDocument();
    expect(screen.getByText(/operating_cash_flow, total_debt/i)).toBeInTheDocument();
  });
});

describe('EvidenceDrawer', () => {
  it('displays cached provenance metadata and filing chunks', () => {
    const sample: EvidenceResponse = {
      cache_record_id: 'rec_acme_10k',
      ticker: 'ACME',
      provider: 'sec_edgar',
      record_type: 'filing_10k',
      endpoint_or_accession: '0000000001-25-000010',
      as_of_date: '2026-02-15',
      filed_at: '2026-02-15',
      retrieved_at: '2026-12-03T10:00:00Z',
      ttl_seconds: 86400,
      status: 'fresh',
      summary_text: 'FY2025 annual report.',
      chunks: [
        {
          form_type: '10-K',
          section_title: 'Item 7',
          filed_at: '2026-02-15',
          chunk_index: 0,
          content: 'Gross margin improved to 55%.',
          highlighted_snippet: 'Gross margin improved to 55%.',
        },
      ],
      raw_preview: { form: '10-K' },
    };

    render(
      <Tooltip.Provider>
        <EvidenceDrawer
          open={true}
          cacheRecordId="rec_acme_10k"
          onOpenChange={() => {}}
          preloadedEvidence={sample}
        />
      </Tooltip.Provider>,
    );

    expect(screen.getByTestId('evidence-drawer')).toBeInTheDocument();
    expect(screen.getByText(/Gross margin improved to 55%/i)).toBeInTheDocument();
    expect(screen.getByText(/0000000001-25-000010/i)).toBeInTheDocument();
  });
});
describe('VerificationPill', () => {
  it('maps backend verified and mismatch statuses to semantic badges', () => {
    const { rerender } = render(<VerificationPill status="verified" />);
    expect(screen.getByText('Verified Math')).toBeInTheDocument();

    rerender(<VerificationPill status="mismatch" />);
    expect(screen.getByText('Numeric Mismatch')).toBeInTheDocument();

    rerender(<VerificationPill status="qualitative_grounded" />);
    expect(screen.getByText('Filing Cited')).toBeInTheDocument();
  });
});
