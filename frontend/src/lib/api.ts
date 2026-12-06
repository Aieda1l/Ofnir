import type {
  CalibrationOverviewResponse,
  CatalystOutcomeRecord,
  DiscoveryRunResult,
  DossierPayload,
  EvidenceResponse,
  HealthResponse,
  PortfolioHolding,
  PortfolioResponse,
  RecalculateResponse,
  ThesisCheckpoint,
  ThesisCreateRequest,
  ThesisListResponse,
  ValidationRunResponse,
  ValuationAssumptions,
  WatchlistItem,
} from './types';

const API_BASE = '/api';

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // fallback to statusText
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>('/health');
}

export function fetchWatchlist(): Promise<WatchlistItem[]> {
  return requestJson<WatchlistItem[]>('/watchlist');
}

export function fetchDossier(symbol: string): Promise<DossierPayload> {
  return requestJson<DossierPayload>(`/tickers/${encodeURIComponent(symbol.toUpperCase())}/dossier`);
}

export function recalculateValuation(
  symbol: string,
  assumptions: ValuationAssumptions,
): Promise<RecalculateResponse> {
  return requestJson<RecalculateResponse>(
    `/tickers/${encodeURIComponent(symbol.toUpperCase())}/recalculate`,
    {
      method: 'POST',
      body: JSON.stringify(assumptions),
    },
  );
}

export function fetchEvidence(cacheRecordId: string, query?: string): Promise<EvidenceResponse> {
  const qs = query ? `?q=${encodeURIComponent(query)}` : '';
  return requestJson<EvidenceResponse>(`/evidence/${encodeURIComponent(cacheRecordId)}${qs}`);
}

export function fetchTheses(symbol: string): Promise<ThesisListResponse> {
  return requestJson<ThesisListResponse>(`/tickers/${encodeURIComponent(symbol.toUpperCase())}/theses`);
}

export function createThesis(
  symbol: string,
  payload: ThesisCreateRequest,
): Promise<ThesisCheckpoint> {
  return requestJson<ThesisCheckpoint>(`/tickers/${encodeURIComponent(symbol.toUpperCase())}/theses`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function runDiscovery(params?: {
  tickers?: string[];
  as_of_date?: string | null;
  force_refresh?: boolean;
}): Promise<DiscoveryRunResult> {
  if (!params) {
    return requestJson<DiscoveryRunResult>('/discovery/screen');
  }
  return requestJson<DiscoveryRunResult>('/discovery/screen', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export function fetchPortfolio(): Promise<PortfolioResponse> {
  return requestJson<PortfolioResponse>('/portfolio');
}

export function evaluatePortfolio(params: {
  cash_usd: number;
  candidate_tickers: string[];
}): Promise<PortfolioResponse> {
  return requestJson<PortfolioResponse>('/portfolio/evaluate', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export function upsertHolding(holding: {
  ticker: string;
  shares: number;
  avg_cost: number;
  sector: string;
  business_model: string;
  acquired_at?: string | null;
  notes?: string;
}): Promise<PortfolioHolding> {
  return requestJson<PortfolioHolding>('/portfolio/holdings', {
    method: 'POST',
    body: JSON.stringify(holding),
  });
}

export function deleteHolding(symbol: string): Promise<{ deleted: boolean; ticker: string }> {
  return requestJson<{ deleted: boolean; ticker: string }>(
    `/portfolio/holdings/${encodeURIComponent(symbol.toUpperCase())}`,
    { method: 'DELETE' },
  );
}

export function runValidation(params?: {
  tickers?: string[];
  persist_to_ledger?: boolean;
}): Promise<ValidationRunResponse> {
  return requestJson<ValidationRunResponse>('/validation/run', {
    method: 'POST',
    body: JSON.stringify(params ?? { persist_to_ledger: true }),
  });
}

export function fetchValidationOverview(): Promise<CalibrationOverviewResponse> {
  return requestJson<CalibrationOverviewResponse>('/validation/overview');
}

export function createCatalystOutcome(payload: {
  thesis_checkpoint_id: string;
  ticker: string;
  catalyst_label: string;
  predicted_probability: number;
  outcome_occurred: boolean;
  resolved_at: string;
  notes?: string;
}): Promise<CatalystOutcomeRecord> {
  return requestJson<CatalystOutcomeRecord>('/validation/outcomes', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export interface StreamStageEvent {
  event: 'stage_start' | 'stage_complete' | 'dossier_ready' | 'error';
  data: Record<string, unknown>;
}

export async function analyzeTickerStream(
  symbol: string,
  options: { force_refresh?: boolean; as_of_date?: string | null },
  onEvent: (ev: StreamStageEvent) => void,
  signal?: AbortSignal,
): Promise<DossierPayload> {
  const response = await fetch(
    `${API_BASE}/tickers/${encodeURIComponent(symbol.toUpperCase())}/analyze`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({
        force_refresh: Boolean(options.force_refresh),
        as_of_date: options.as_of_date ?? null,
      }),
      signal,
    },
  );

  if (!response.ok || !response.body) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const parsed = (await response.json()) as { detail?: string };
      if (parsed?.detail) detail = parsed.detail;
    } catch {
      // ignore parse failure
    }
    throw new ApiError(response.status, detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let resolvedDossier: DossierPayload | null = null;

  const processBlock = (rawBlock: string) => {
    const lines = rawBlock.split(/\r?\n/);
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    const rawData = dataLines.join('\n');
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(rawData) as Record<string, unknown>;
    } catch {
      return;
    }
    if (
      eventName === 'stage_start' ||
      eventName === 'stage_complete' ||
      eventName === 'dossier_ready' ||
      eventName === 'error'
    ) {
      onEvent({ event: eventName, data: parsed });
    }
    if (eventName === 'error') {
      throw new ApiError(500, String(parsed.message ?? 'Analysis pipeline error'));
    }
    if (eventName === 'dossier_ready' && parsed.dossier) {
      resolvedDossier = parsed.dossier as DossierPayload;
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() ?? '';
    for (const block of blocks) {
      if (block.trim()) processBlock(block);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }

  if (!resolvedDossier) {
    return fetchDossier(symbol);
  }
  return resolvedDossier;
}