"""Shared wire primitives. Strict JSON validation is the public decoding boundary."""
from datetime import date, timedelta
from enum import StrEnum
from hashlib import sha256
import json
from typing import Annotated, Literal, Self
from uuid import NAMESPACE_URL, uuid5

from pydantic import AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

CONTRACT_VERSION = "1.0.0"
SAFE_INT = 2**53 - 1
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
Count = Annotated[int, Field(strict=True, ge=0, le=SAFE_INT)]
Positive = Annotated[int, Field(strict=True, gt=0, le=SAFE_INT)]
Measure = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Digest = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]


def check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def utc_only(value):
    check(value.utcoffset() == timedelta(0), "UTC offset required")
    return value


UTC = Annotated[AwareDatetime, AfterValidator(utc_only)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)
    schema_version: Literal["1.0.0"] = CONTRACT_VERSION


class SourceID(StrEnum):
    OPENLIGADB = "openligadb"
    OPENFOOTBALL_CSV = "openfootball_csv"


class SourceFormat(StrEnum):
    JSON = "json"
    CSV = "csv"


class MatchStatus(StrEnum):
    COMPLETED = "completed"
    SCHEDULED = "scheduled"
    NOT_FINISHED = "not_finished"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class ScoreType(StrEnum):
    AFTER_90_MINUTES = "after_90_minutes"


class QualityStatus(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    BLOCKED = "blocked"
    NOT_EVALUATED = "not_evaluated"
    NOT_AVAILABLE = "not_available"


class AvailabilityStatus(StrEnum):
    READY = "ready"
    MISSING = "missing"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"
    BLOCKED = "blocked"


class EngineeringOutcome(StrEnum):
    SUCCESS = "success"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BUDGET_EXCEEDED = "budget_exceeded"


class AnalysisState(StrEnum):
    QUEUED = "queued"
    RESOLVING_INTENT = "resolving_intent"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    CHECKING_CATALOG = "checking_catalog"
    AWAITING_DATA = "awaiting_data"
    QUERYING = "querying"
    VALIDATING_RESULTS = "validating_results"
    GENERATING_DASHBOARD = "generating_dashboard"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    PARTIAL = "partial"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BUDGET_EXCEEDED = "budget_exceeded"


ExecutionMode = Literal["baseline", "agentic"]
IngestionMode = Literal["full", "incremental", "no_op"]
Severity = Literal["info", "warning", "error", "critical"]
ErrorCode = Literal["unsupported_scope", "source_unavailable", "rate_limited", "invalid_payload",
                    "schema_mismatch", "ambiguous_entity", "conflicting_result", "failed_quality",
                    "insufficient_coverage", "invalid_sql", "query_failed", "budget_exceeded",
                    "cancelled", "approval_required", "internal_error"]


class DataScope(Contract):
    competition_id: Identifier
    season_id: Identifier
    date_from: date | None = None
    date_to: date | None = None
    team_ids: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        check(not self.date_from or not self.date_to or self.date_from <= self.date_to, "reversed dates")
        check(len(set(self.team_ids)) == len(self.team_ids), "duplicate team")
        return self


class ErrorInfo(Contract):
    code: ErrorCode
    message: Identifier
    retryable: bool
    scope: DataScope | None = None
    details: tuple[Identifier, ...] = ()


class FieldRequirement(Contract):
    category: Identifier
    fields: Annotated[tuple[Identifier, ...], Field(min_length=1)]


class FreshnessPolicy(Contract):
    mode: Literal["latest_verified_historical", "max_age"]
    max_age_seconds: Count | None = None
    as_of: date | None = None

    @model_validator(mode="after")
    def validate_age(self) -> Self:
        check((self.mode == "max_age") == (self.max_age_seconds is not None), "max_age requires seconds")
        return self


class CoverageRequirement(Contract):
    mode: Literal["full", "allow_partial"]


class Budget(Contract):
    max_tool_calls: Count
    max_model_calls: Count
    max_retries: Count
    max_tokens: Count
    max_elapsed_seconds: Count
    max_source_requests: Count | None = None
    max_query_rows: Count | None = None


class BudgetUsage(Contract):
    tool_calls: Count
    model_calls: Count
    retries: Count
    tokens: Count
    elapsed_seconds: Measure
    source_requests: Count | None = None
    query_rows: Count | None = None


class TableVersionRef(Contract):
    table_name: Annotated[str, Field(pattern=r"^(silver|gold|catalog)\.[a-z][a-z0-9_]*$")]
    delta_version: Count


class RunContext(Contract):
    run_id: Identifier
    request_id: Identifier
    correlation_id: Identifier
    mode: ExecutionMode
    started_at_utc: UTC
    idempotency_key: Identifier


def canonical_json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: object) -> str:
    return sha256(canonical_json(value).encode()).hexdigest()


def stable_id(kind: str, *parts: str) -> str:
    check(all(p.strip() for p in (kind, *parts)), "empty identity component")
    return str(uuid5(NAMESPACE_URL, canonical_json(["agentic-football-lakehouse", kind, *parts])))


def team_id(immutable_registry_key: str) -> str:
    return stable_id("team", immutable_registry_key)


def match_id(scope: DataScope, home: str, away: str, *, double_round_robin: bool,
             fixture_discriminator: str | None = None) -> str:
    check(home != away, "identical opponents")
    check(double_round_robin or bool(fixture_discriminator), "verified fixture slot required")
    check(not double_round_robin or fixture_discriminator in (None, "regular"), "unexpected regular slot")
    return stable_id("match", scope.competition_id, scope.season_id, home, away,
                     fixture_discriminator or "regular")

