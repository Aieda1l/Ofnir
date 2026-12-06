"""FastAPI REST + native SSE application for the Ofnir workstation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.staticfiles import StaticFiles

from ofnir.api.schemas import (
    AnalyzeRequest,
    CalibrationOverviewResponse,
    CatalystOutcomeCreateRequest,
    DiscoveryRequest,
    DiscoveryRunResult,
    DossierPayload,
    EvidenceResponse,
    HealthResponse,
    PortfolioEvaluateRequest,
    PortfolioHoldingUpsertRequest,
    PortfolioResponse,
    RecalculateResponse,
    ThesisCreateRequest,
    ThesisListResponse,
    ValidationRunRequest,
    ValidationRunResponse,
    WatchlistItem,
)
from ofnir.api.service import OfnirWorkstationService
from ofnir.config import Settings, get_settings
from ofnir.quant.valuation import ValuationAssumptions
from ofnir.storage.models import (
    CatalystOutcomeRecord,
    PortfolioHolding,
    ThesisCheckpoint,
)

_LOCAL_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:6006",
    "http://127.0.0.1:6006",
]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create a configured FastAPI workstation app bound to local SQLite storage."""
    resolved_settings = settings or get_settings()
    service = OfnirWorkstationService(resolved_settings)

    app = FastAPI(
        title="Ofnir Equity Research Workstation API",
        version="0.2.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.state.service = service
    app.state.settings = resolved_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_LOCAL_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return service.get_health()

    @app.get("/api/watchlist", response_model=list[WatchlistItem])
    def watchlist() -> list[WatchlistItem]:
        return service.list_watchlist()

    @app.post("/api/tickers/{symbol}/analyze", response_class=EventSourceResponse)
    async def analyze_ticker_stream(
        symbol: str,
        body: AnalyzeRequest | None = None,
    ) -> AsyncIterator[ServerSentEvent]:
        req = body or AnalyzeRequest()
        queue: asyncio.Queue[tuple[str, dict[str, Any]] | None] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def _on_stage(event: str, stage: str, detail: dict[str, Any]) -> None:
            payload = {"stage": stage, **detail}
            loop.call_soon_threadsafe(queue.put_nowait, (event, payload))

        def _worker() -> None:
            try:
                dossier = service.analyze_ticker(
                    symbol,
                    force_refresh=req.force_refresh,
                    as_of_date=req.as_of_date,
                    on_stage=_on_stage,
                )
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    (
                        "dossier_ready",
                        {
                            "ticker": dossier.ticker,
                            "run_id": dossier.run_id,
                            "risk_gate_status": dossier.risk_gate.status,
                            "dossier": dossier.model_dump(mode="json"),
                        },
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    ("error", {"ticker": symbol.upper(), "message": str(exc)}),
                )
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        worker_task = asyncio.create_task(asyncio.to_thread(_worker))
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                ev_name, ev_data = item
                yield ServerSentEvent(event=ev_name, data=ev_data)
        finally:
            await worker_task

    @app.get("/api/tickers/{symbol}/dossier", response_model=DossierPayload)
    def get_dossier(symbol: str) -> DossierPayload:
        try:
            dossier = service.get_dossier(symbol)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if dossier is None:
            raise HTTPException(
                status_code=404,
                detail=f"No cached dossier found for {symbol.upper()}. Run analyze first.",
            )
        return dossier

    @app.post("/api/tickers/{symbol}/recalculate", response_model=RecalculateResponse)
    def recalculate_valuation(
        symbol: str, assumptions: ValuationAssumptions
    ) -> RecalculateResponse:
        try:
            return service.recalculate_valuation(symbol, assumptions)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/evidence/{cache_record_id}", response_model=EvidenceResponse)
    def get_evidence(
        cache_record_id: str,
        q: str | None = Query(default=None, description="Optional FTS5 highlight query"),
    ) -> EvidenceResponse:
        evidence = service.get_evidence(cache_record_id, query=q)
        if evidence is None:
            raise HTTPException(
                status_code=404,
                detail=f"Cache record {cache_record_id!r} not found.",
            )
        return evidence

    @app.get("/api/tickers/{symbol}/theses", response_model=ThesisListResponse)
    def list_theses(symbol: str) -> ThesisListResponse:
        try:
            return service.list_theses(symbol)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/tickers/{symbol}/theses", response_model=ThesisCheckpoint)
    def create_thesis(symbol: str, req: ThesisCreateRequest) -> ThesisCheckpoint:
        try:
            return service.create_thesis(symbol, req)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/discovery/screen", response_model=DiscoveryRunResult)
    def run_discovery_post(req: DiscoveryRequest | None = None) -> DiscoveryRunResult:
        try:
            return service.run_discovery(req or DiscoveryRequest())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/discovery/screen", response_model=DiscoveryRunResult)
    def run_discovery_get(as_of_date: str | None = None) -> DiscoveryRunResult:
        return service.run_discovery(DiscoveryRequest(as_of_date=as_of_date))

    @app.get("/api/portfolio", response_model=PortfolioResponse)
    def get_portfolio(cash_usd: float = Query(default=25_000.0, ge=0.0)) -> PortfolioResponse:
        return service.evaluate_portfolio_intelligence(PortfolioEvaluateRequest(cash_usd=cash_usd))

    @app.post("/api/portfolio/evaluate", response_model=PortfolioResponse)
    def evaluate_portfolio_endpoint(req: PortfolioEvaluateRequest) -> PortfolioResponse:
        try:
            return service.evaluate_portfolio_intelligence(req)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/portfolio/holdings", response_model=PortfolioHolding)
    def upsert_holding(req: PortfolioHoldingUpsertRequest) -> PortfolioHolding:
        try:
            return service.upsert_holding(req)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/api/portfolio/holdings/{symbol}")
    def delete_holding(symbol: str) -> dict[str, Any]:
        try:
            deleted = service.delete_holding(symbol)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"ticker": symbol.upper(), "deleted": deleted}

    @app.post("/api/validation/run", response_model=ValidationRunResponse)
    def run_validation(req: ValidationRunRequest | None = None) -> ValidationRunResponse:
        try:
            return service.run_validation(req or ValidationRunRequest())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/validation/overview", response_model=CalibrationOverviewResponse)
    def get_validation_overview() -> CalibrationOverviewResponse:
        return service.get_validation_overview()

    @app.post("/api/validation/outcomes", response_model=CatalystOutcomeRecord)
    def record_catalyst_outcome(
        req: CatalystOutcomeCreateRequest,
    ) -> CatalystOutcomeRecord:
        try:
            return service.record_catalyst_outcome(req)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    frontend_dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if frontend_dist.exists() and (frontend_dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="spa")

    return app


app = create_app()
