from datetime import date
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .agents import ClarificationRequest, ClarificationResponse, verify_scopes
from .catalog import AvailabilityRequest, AvailabilityResponse, QualityReport, RegistryEntry, SeasonTeamOption
from .common import (AnalysisState, Contract, Count, DataScope, ErrorInfo, Identifier, UTC, check)
from .dashboards import DashboardDatasetResponse, DashboardSpec
from .engineering import ApprovalDecision, ApprovalRequest
from .gold import KPIDefinition
from .monitoring import BenchmarkSummary, RunMetric
from .sql import TemplateParameters


class Filters(Contract):
    country_ids: tuple[Identifier, ...] = ()
    competition_ids: tuple[Identifier, ...] = ()
    season_ids: tuple[Identifier, ...] = ()
    team_ids: tuple[Identifier, ...] = ()
    date_from: date | None = None
    date_to: date | None = None

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        check(not self.date_from or not self.date_to or self.date_from <= self.date_to, "reversed dates")
        for ids in (self.country_ids, self.competition_ids, self.season_ids, self.team_ids):
            check(len(set(ids)) == len(ids), "duplicate filter")
        return self


class AgenticRequest(Contract):
    mode: Literal["agentic"]
    prompt: Annotated[str, Field(min_length=1, max_length=4000, pattern=r"\S")]
    filters: Filters | None = None
    output_preference: Literal["auto", "chart", "dashboard"] = "auto"
    chart_type: Literal["bar", "line", "scatter", "table", "kpi"] | None = None
    idempotency_key: Identifier


class BaselineRequest(Contract):
    mode: Literal["baseline"]
    scopes: tuple[DataScope, ...]
    analysis_template_id: Identifier
    parameters: TemplateParameters
    idempotency_key: Identifier

    @model_validator(mode="after")
    def check_scopes(self) -> Self:
        verify_scopes(self.scopes)
        return self


CreateAnalysisRequest = Annotated[AgenticRequest | BaselineRequest, Field(discriminator="mode")]


class AnalysisAccepted(Contract):
    request_id: Identifier
    state: Literal["queued"]
    status_url: Annotated[str, Field(pattern=r"^/api/analytics/requests/[A-Za-z0-9_-]+$")]


class AnalysisStatusResponse(Contract):
    request_id: Identifier
    state: AnalysisState
    stage: Identifier
    summary: Identifier
    scopes: tuple[DataScope, ...]
    clarification: ClarificationRequest | None = None
    approval_id: Identifier | None = None
    dashboard_id: Identifier | None = None
    warnings: tuple[Identifier, ...] = ()
    error: ErrorInfo | None = None

    @model_validator(mode="after")
    def check_state(self) -> Self:
        check(not self.dashboard_id or self.state in ("completed", "partial"), "premature result")
        check(self.state != "completed" or self.dashboard_id is not None, "verified output required")
        check((self.state == "awaiting_approval") == bool(self.approval_id), "approval mismatch")
        check((self.state == "awaiting_clarification") == bool(self.clarification), "clarification mismatch")
        check(self.state not in ("failed", "unsupported", "budget_exceeded", "cancelled") or self.error is not None,
              "terminal diagnostic required")
        return self


class ProgressEvent(Contract):
    event_id: Identifier
    sequence: Count
    request_id: Identifier
    timestamp_utc: UTC
    state: AnalysisState
    stage: Identifier
    message: Identifier


class CancelRequest(Contract):
    reason: Identifier | None = None


class Page(Contract):
    offset: Count = 0
    limit: Annotated[int, Field(ge=1, le=10000)] = 100


class Country(Contract):
    country_id: Identifier
    name: Identifier


class CompetitionFilter(Contract):
    country_id: Identifier | None = None


class RunDetail(Contract):
    metric: RunMetric
    quality_reports: tuple[QualityReport, ...]


class Health(Contract):
    ready: bool
    dependencies: dict[Identifier, bool]


class AnalyticsService(Protocol):
    def submit(self, request: CreateAnalysisRequest) -> AnalysisAccepted: ...
    def resume(self, response: ClarificationResponse) -> AnalysisStatusResponse: ...
    def status(self, request_id: str) -> AnalysisStatusResponse: ...
    def output(self, request_id: str) -> DashboardSpec | None: ...


# method, path, request body/query model, successful response, HTTP status
ENDPOINTS = (
    ("POST", "/api/analytics/requests", CreateAnalysisRequest, AnalysisAccepted, 202),
    ("GET", "/api/analytics/requests/{id}", None, AnalysisStatusResponse, 200),
    ("GET", "/api/analytics/requests/{id}/events", None, ProgressEvent, 200),
    ("POST", "/api/analytics/requests/{id}/clarification", ClarificationResponse, AnalysisStatusResponse, 200),
    ("POST", "/api/analytics/requests/{id}/cancel", CancelRequest, AnalysisStatusResponse, 200),
    ("GET", "/api/dashboards/{id}", None, DashboardSpec, 200),
    ("GET", "/api/dashboards/{id}/datasets/{dataset_id}", Page, DashboardDatasetResponse, 200),
    ("GET", "/api/catalog/countries", None, list[Country], 200),
    ("GET", "/api/catalog/competitions", CompetitionFilter, list[RegistryEntry], 200),
    ("GET", "/api/catalog/competitions/{competition_id}/seasons/{season_id}/teams", None, list[SeasonTeamOption], 200),
    ("GET", "/api/catalog/coverage", AvailabilityRequest, AvailabilityResponse, 200),
    ("GET", "/api/catalog/kpis", None, list[KPIDefinition], 200),
    ("GET", "/api/operations/runs", Page, list[RunMetric], 200),
    ("GET", "/api/operations/runs/{id}", None, RunDetail, 200),
    ("GET", "/api/operations/approvals/{id}", None, ApprovalRequest, 200),
    ("POST", "/api/operations/approvals/{id}", ApprovalDecision, ApprovalDecision, 200),
    ("GET", "/api/operations/benchmarks", Page, list[BenchmarkSummary], 200),
    ("GET", "/health", None, Health, 200),
)
