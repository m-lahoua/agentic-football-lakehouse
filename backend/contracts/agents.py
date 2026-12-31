from datetime import date
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .catalog import AvailabilityRequest, PublicationManifest
from .common import (AnalysisState, AvailabilityStatus, Budget, BudgetUsage, Contract, Count, DataScope, EngineeringOutcome,
                     ErrorInfo, FieldRequirement, FreshnessPolicy, CoverageRequirement, Identifier,
                     QualityStatus, TableVersionRef, UTC, check)
from .engineering import JobRef, JobStatus


def verify_scopes(scopes: tuple[DataScope, ...]) -> None:
    keys = [(s.competition_id, s.season_id, s.date_from, s.date_to, tuple(sorted(s.team_ids))) for s in scopes]
    check(bool(keys) and len(set(keys)) == len(keys), "empty or duplicated scopes")


class ResolvedAnalysisIntent(Contract):
    request_id: Identifier
    output_kind: Literal["dashboard", "chart", "comparison", "trend", "standings", "summary"]
    scopes: tuple[DataScope, ...]
    metric_ids: tuple[Identifier, ...]
    dimensions: tuple[Identifier, ...]
    granularity: Identifier
    chart_preference: Literal["bar", "line", "scatter", "table", "kpi"] | None = None
    as_of: date | None = None
    required_data: tuple[FieldRequirement, ...]
    freshness_policy: FreshnessPolicy
    coverage_requirement: CoverageRequirement
    budget: Budget
    exclusions: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def validate_intent(self) -> Self:
        verify_scopes(self.scopes)
        return self


class ClarificationRequest(Contract):
    request_id: Identifier
    question: Identifier
    missing_fields: tuple[Identifier, ...]
    candidate_ids: tuple[Identifier, ...]


class ClarificationResponse(Contract):
    request_id: Identifier
    selection_ids: tuple[Identifier, ...] = ()
    clarification: Identifier | None = None

    @model_validator(mode="after")
    def answered(self) -> Self:
        check(bool(self.selection_ids or self.clarification), "empty clarification")
        return self


class EngineeringRequest(AvailabilityRequest):
    request_id: Identifier
    parent_analytics_request_id: Identifier
    scope_id: Identifier
    remaining_budget: Budget
    idempotency_key: Identifier
    created_at_utc: UTC

    def validate_parent(self, intent: ResolvedAnalysisIntent, remaining: Budget) -> None:
        check(self.parent_analytics_request_id == intent.request_id and self.scope in intent.scopes, "outside parent scope")
        for name in Budget.model_fields:
            if name == "schema_version":
                continue
            allocation = getattr(self.remaining_budget, name)
            for limit in (getattr(remaining, name), getattr(intent.budget, name)):
                check(limit is None or (allocation is not None and allocation <= limit), "outside parent budget")


class EngineeringResponse(Contract):
    request_id: Identifier
    parent_analytics_request_id: Identifier
    scope_id: Identifier
    scope: DataScope
    outcome: EngineeringOutcome
    scope_verified: bool
    result_quality: QualityStatus
    readiness: AvailabilityStatus
    manifest: PublicationManifest | None
    verified_versions: tuple[TableVersionRef, ...]
    gaps: tuple[Identifier, ...]
    run_ids: tuple[Identifier, ...]
    quality_report_ids: tuple[Identifier, ...]
    warnings: tuple[Identifier, ...]
    error: ErrorInfo | None
    budget_used: BudgetUsage

    @model_validator(mode="after")
    def verify_outcome(self) -> Self:
        if self.outcome == EngineeringOutcome.SUCCESS:
            m = self.manifest
            check(self.scope_verified and self.readiness == AvailabilityStatus.READY and not self.error and not self.gaps,
                  "success requires verified readiness")
            check(self.result_quality in ("passed", "warning") and m is not None and m.scope == self.scope
                  and m.status in ("passed", "warning") and set(self.verified_versions) == set(m.versions)
                  and set(m.quality_report_ids) <= set(self.quality_report_ids) and bool(self.run_ids),
                  "success requires matching publication evidence")
        else:
            check(not self.scope_verified and self.readiness != AvailabilityStatus.READY and bool(self.gaps or self.error),
                  "non-success requires diagnostics")
            code = {EngineeringOutcome.UNSUPPORTED: "unsupported_scope", EngineeringOutcome.CANCELLED: "cancelled",
                    EngineeringOutcome.BUDGET_EXCEEDED: "budget_exceeded"}.get(self.outcome)
            if code:
                check(self.error is not None and self.error.code == code, "outcome/error mismatch")
        return self


TERMINAL = frozenset(("completed", "partial", "unsupported", "failed", "cancelled", "budget_exceeded"))
NEXT = {
    "queued": ("resolving_intent",), "resolving_intent": ("awaiting_clarification", "checking_catalog"),
    "awaiting_clarification": ("resolving_intent",), "checking_catalog": ("awaiting_data", "querying"),
    "awaiting_data": ("checking_catalog", "awaiting_approval"), "awaiting_approval": ("awaiting_data",),
    "querying": ("validating_results",), "validating_results": ("querying", "generating_dashboard"),
    "generating_dashboard": ("completed", "partial"),
}


def valid_transition(current: AnalysisState, following: AnalysisState) -> bool:
    return current not in TERMINAL and (following in NEXT[current] or following in
           ("unsupported", "failed", "cancelled", "budget_exceeded", "partial"))


class ActionSummary(Contract):
    stage: AnalysisState
    at_utc: UTC
    message: Identifier
    evidence_ref: Identifier | None = None


class WorkflowState(Contract):
    request_id: Identifier
    state: AnalysisState
    scopes: tuple[DataScope, ...]
    history: Annotated[tuple[ActionSummary, ...], Field(max_length=200)]
    iterations: Count
    used: BudgetUsage
    remaining: Budget
    child_job_ids: tuple[Identifier, ...]
    attempted_gap_fingerprints: tuple[Identifier, ...]
    approval_id: Identifier | None = None
    result_ref: Identifier | None = None

    @model_validator(mode="after")
    def validate_resume(self) -> Self:
        check((self.state == "awaiting_approval") == bool(self.approval_id), "approval reference mismatch")
        check(not self.result_ref or self.state in ("completed", "partial"), "premature result")
        check(len(set(self.attempted_gap_fingerprints)) == len(self.attempted_gap_fingerprints), "repeated unchanged gap")
        return self


class EngineeringService(Protocol):
    def submit(self, request: EngineeringRequest) -> JobRef: ...
    def status(self, job_id: str) -> JobStatus: ...
    def result(self, job_id: str) -> EngineeringResponse | None: ...
