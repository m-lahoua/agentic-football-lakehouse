"""Submission ports are synchronous metadata calls. A JobRef tracks durable asynchronous work."""
from datetime import date
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .bronze import IngestionCheckpoint, IngestionResult
from .catalog import AvailabilityRequest, QualityReport, SourceCapability
from .common import (Budget, Contract, Count, DataScope, EngineeringOutcome, ErrorInfo, Identifier,
                     IngestionMode, Positive, RunContext, SourceID, TableVersionRef, UTC, check)
from .silver import RULES


class SourceSelection(Contract):
    source_id: SourceID
    scope: DataScope
    object_key: Annotated[str, Field(pattern="^[a-zA-Z0-9_-]+$")]
    matchday: Positive | None = None


class IngestionRequest(Contract):
    source: SourceSelection
    context: RunContext
    mode: IngestionMode
    budget: Budget


class SchemaObservation(Contract):
    fingerprint: Identifier
    mapping_version: Identifier | None
    field_types: dict[Identifier, Identifier]
    warnings: tuple[Identifier, ...]


class CandidateInput(Contract):
    scope: DataScope
    staging_ref: Identifier
    fields: tuple[Identifier, ...] = ()
    source_checkpoint_refs: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def unique_inputs(self) -> Self:
        check(len(set(self.source_checkpoint_refs)) == len(self.source_checkpoint_refs), "duplicate candidate checkpoint")
        return self


class Profile(Contract):
    profile_id: Identifier
    candidate: CandidateInput
    rows: Count
    duplicates: Count
    null_counts: dict[Identifier, Count]
    schema_observation: SchemaObservation
    ranges: dict[Identifier, tuple[Identifier, Identifier]]


class RuleRequest(Contract):
    candidate: CandidateInput
    rule_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    profile_id: Identifier

    @model_validator(mode="after")
    def known_rules(self) -> Self:
        check(set(self.rule_ids) <= RULES.keys(), "unregistered quality rule")
        return self


class SchemaDiff(Contract):
    added: tuple[Identifier, ...]
    removed: tuple[Identifier, ...]
    changed_types: tuple[Identifier, ...]
    compatibility: Literal["compatible", "approval_required", "blocked"]


class EntityCandidates(Contract):
    state: Literal["verified", "ambiguous", "unresolved"]
    candidate_ids: Annotated[tuple[Identifier, ...], Field(max_length=50)]
    evidence_refs: tuple[Identifier, ...]


class HeaderOperation(Contract):
    operation_id: Literal["normalize_header"]
    source_header: Literal["Round", "Matchday"]


class ScoreOperation(Contract):
    operation_id: Literal["parse_score"]
    source_field: Literal["FT"]


class DateOperation(Contract):
    operation_id: Literal["normalize_date"]
    source_field: Literal["Date", "matchDateTime", "matchDateTimeUTC"]


class AliasOperation(Contract):
    operation_id: Literal["map_team_alias"]
    reviewed_mapping_id: Identifier


class DeduplicateOperation(Contract):
    operation_id: Literal["deduplicate_fixture"]
    fixture_registry_version: Identifier


class ReconcileOperation(Contract):
    operation_id: Literal["reconcile_sources"]
    reconciliation_policy_id: Identifier


class QuarantineOperation(Contract):
    operation_id: Literal["quarantine_invalid"]
    finding_id: Identifier


class SchemaOperation(Contract):
    operation_id: Literal["map_compatible_schema"]
    reviewed_mapping_id: Identifier


Operation = Annotated[HeaderOperation | ScoreOperation | DateOperation | AliasOperation |
                      DeduplicateOperation | ReconcileOperation | QuarantineOperation | SchemaOperation,
                      Field(discriminator="operation_id")]


class ApprovalRequest(Contract):
    approval_id: Identifier
    request_id: Identifier
    scope: DataScope
    operation: Operation
    reason: Identifier
    evidence: tuple[Identifier, ...]
    requested_at_utc: UTC


class ApprovalDecision(Contract):
    approval_id: Identifier
    decision: Literal["approved", "rejected"]
    actor_id: Identifier
    decided_at_utc: UTC


class TransformRequest(Contract):
    operation: Operation
    candidate: CandidateInput
    context: RunContext
    approval_request: ApprovalRequest | None = None
    decision: ApprovalDecision | None = None

    @model_validator(mode="after")
    def check_approval(self) -> Self:
        if isinstance(self.operation, (AliasOperation, SchemaOperation)) or self.approval_request or self.decision:
            a, d = self.approval_request, self.decision
            check(bool(a and d and a.operation == self.operation and a.scope == self.candidate.scope
                       and a.request_id == self.context.request_id and d.approval_id == a.approval_id
                       and d.decision == "approved" and d.decided_at_utc >= a.requested_at_utc), "bound approval required")
        return self


class MergeRequest(Contract):
    candidate: CandidateInput
    mapping_version: Identifier
    validation: QualityReport
    context: RunContext

    @model_validator(mode="after")
    def verified(self) -> Self:
        check(self.validation.scope == self.candidate.scope and self.validation.status in ("passed", "warning"),
              "verified candidate required")
        check(self.validation.candidate_ref == self.candidate.staging_ref, "quality report belongs to another candidate")
        return self


class RefreshRequest(Contract):
    scope: DataScope
    metric_ids: tuple[Identifier, ...]
    silver_versions: Annotated[tuple[TableVersionRef, ...], Field(min_length=1)]
    silver_quality_report_id: Identifier
    as_of: date
    context: RunContext

    @model_validator(mode="after")
    def silver_inputs(self) -> Self:
        from .gold import KPI_REGISTRY
        check(all(v.table_name.startswith("silver.") for v in self.silver_versions), "Silver inputs required")
        check(len({v.table_name for v in self.silver_versions}) == len(self.silver_versions), "ambiguous Silver inputs")
        check(set(self.metric_ids) <= KPI_REGISTRY.keys(), "unregistered metric")
        return self


class ProcessingResult(Contract):
    scope: DataScope
    output_ref: Identifier
    versions: tuple[TableVersionRef, ...]
    quality_report_id: Identifier
    inserted: Count
    updated: Count
    deduplicated: Count
    quarantined: Count
    lineage_refs: tuple[Identifier, ...]


class JobRef(Contract):
    job_id: Identifier
    context: RunContext
    submitted_at_utc: UTC


class JobStatus(JobRef):
    state: Literal["queued", "running", "approval_required"] | EngineeringOutcome
    stage: Identifier
    updated_at_utc: UTC
    approval_id: Identifier | None = None
    retryable: bool

    @model_validator(mode="after")
    def check_wait(self) -> Self:
        check((self.state == "approval_required") == bool(self.approval_id), "approval reference mismatch")
        check(self.updated_at_utc >= self.submitted_at_utc, "job status predates submission")
        return self


class JobResult(Contract):
    job: JobRef
    completed_at_utc: UTC
    outcome: EngineeringOutcome
    output: IngestionResult | ProcessingResult | None
    error: ErrorInfo | None

    @model_validator(mode="after")
    def check_output(self) -> Self:
        check(self.completed_at_utc >= self.job.submitted_at_utc, "completion predates submission")
        if self.outcome == EngineeringOutcome.SUCCESS:
            check(self.output is not None and self.error is None, "verified output required")
        else:
            check(self.error is not None, "diagnostic required")
        return self


class SourcePort(Protocol):
    def check_source_coverage(self, request: AvailabilityRequest) -> tuple[SourceCapability, ...]: ...
    def inspect_source_schema(self, selection: SourceSelection, sample_limit: Positive) -> SchemaObservation: ...
    def get_checkpoint(self, selection: SourceSelection) -> IngestionCheckpoint | None: ...
    def submit_ingestion(self, request: IngestionRequest) -> JobRef: ...


class JobReader(Protocol):
    def get_job_status(self, job_id: str) -> JobStatus: ...
    def get_job_result(self, job_id: str) -> JobResult | None: ...


class ApprovalPort(Protocol):
    def get_approval_request(self, approval_id: Identifier) -> ApprovalRequest | None: ...
    def submit_approval_decision(self, decision: ApprovalDecision) -> ApprovalDecision: ...


class QualityPort(Protocol):
    def list_pending_checkpoint_refs(self, competition_id: Identifier, season_id: Identifier) -> tuple[Identifier, ...]: ...
    def prepare_candidate(self, scope: DataScope, source_checkpoint_refs: tuple[Identifier, ...]) -> CandidateInput: ...
    def profile_data(self, candidate: CandidateInput) -> Profile: ...
    def detect_anomalies(self, request: RuleRequest) -> QualityReport: ...
    def validate_data(self, request: RuleRequest) -> QualityReport: ...
    def inspect_schema_diff(self, observed: SchemaObservation, mapping_version: str) -> SchemaDiff: ...
    def resolve_entity_candidates(self, scope: DataScope, entity_type: str, source_ref: str) -> EntityCandidates: ...


class TransformationPort(Protocol):
    def apply_transformation(self, request: TransformRequest) -> JobRef: ...
    def merge_silver(self, request: MergeRequest) -> JobRef: ...
    def refresh_gold(self, request: RefreshRequest) -> JobRef: ...
