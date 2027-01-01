from datetime import date, datetime
import re
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .agents import verify_scopes
from .catalog import PublicationManifest
from .common import (AvailabilityStatus, Contract, Count, DataScope, Identifier, Measure,
                     Positive, QualityStatus, SAFE_INT, TableVersionRef, check, utc_only)
from .gold import KPI_REGISTRY

Scalar = str | bool | Annotated[int, Field(ge=-SAFE_INT, le=SAFE_INT)] | float | None
ColumnName = Annotated[str, Field(pattern="^[a-z][a-z0-9_]*$")]


class ColumnDescriptor(Contract):
    name: ColumnName
    datatype: Literal["string", "integer", "number", "boolean", "date", "datetime"]
    nullable: bool
    metric_id: Identifier | None = None
    unit: Identifier | None = None
    description: str | None = None

    def validate_cell(self, value: Scalar) -> None:
        if value is None:
            check(self.nullable, "unexpected null")
        elif self.datatype == "integer":
            check(type(value) is int and abs(value) <= SAFE_INT, "safe integer required")
        elif self.datatype == "number":
            check(type(value) in (int, float) and (not float(value).is_integer() or abs(value) <= SAFE_INT), "unsafe number")
        elif self.datatype == "boolean":
            check(type(value) is bool, "boolean required")
        else:
            check(type(value) is str, "string required")
            if self.datatype == "date":
                check(bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)), "ISO date required")
                date.fromisoformat(value)
            elif self.datatype == "datetime":
                check("T" in value, "ISO datetime required")
                utc_only(datetime.fromisoformat(value.replace("Z", "+00:00")))

    @model_validator(mode="after")
    def metric_unit(self) -> Self:
        if self.metric_id:
            metric = KPI_REGISTRY.get(self.metric_id)
            check(metric is not None and self.unit == metric.unit, "unregistered metric or incorrect unit")
        return self


class Snapshot(Contract):
    manifest_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    versions: Annotated[tuple[TableVersionRef, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_references(self) -> Self:
        check(len(set(self.manifest_ids)) == len(self.manifest_ids), "duplicate snapshot manifest")
        check(len(set(self.versions)) == len(self.versions), "duplicate snapshot table version")
        if len(self.manifest_ids) == 1:
            check(len({v.table_name for v in self.versions}) == len(self.versions), "ambiguous single publication snapshot")
        return self

    def resolve_publications(self, scopes: tuple[DataScope, ...],
                             manifests: tuple[PublicationManifest, ...]) -> dict[DataScope, PublicationManifest]:
        """Bind each requested scope to verified catalog evidence and check the exact version union."""
        check(len(manifests) == len(self.manifest_ids)
              and {manifest.publication_manifest_id for manifest in manifests} == set(self.manifest_ids),
              "snapshot manifest mismatch")
        by_scope = {manifest.scope: manifest for manifest in manifests}
        check(len(by_scope) == len(manifests) == len(scopes) and by_scope.keys() == set(scopes), "snapshot scope mismatch")
        check(all(manifest.status in (QualityStatus.PASSED, QualityStatus.WARNING) for manifest in manifests),
              "snapshot requires verified publications")
        check({version for manifest in manifests for version in manifest.versions} == set(self.versions),
              "snapshot version mismatch")
        return by_scope


class TemplateParameters(Contract):
    window_n: Positive | None = None
    venue: Literal["home", "away"] | None = None
    as_of: date | None = None


class QueryRequest(Contract):
    request_id: Identifier
    query_id: Identifier
    sql: Annotated[str, Field(min_length=1, max_length=32000, pattern=r"\S")] | None = None
    analysis_template_id: Identifier | None = None
    parameters: TemplateParameters | None = None
    scopes: tuple[DataScope, ...]
    metric_ids: tuple[Identifier, ...]
    grain: Identifier
    snapshot: Snapshot
    max_rows: Positive
    timeout_seconds: Positive

    @model_validator(mode="after")
    def query_source(self) -> Self:
        verify_scopes(self.scopes)
        check(len(self.scopes) == len(self.snapshot.manifest_ids), "one publication per query scope required")
        check(bool(self.sql) != bool(self.analysis_template_id), "choose SQL or template")
        check(self.parameters is None or bool(self.analysis_template_id), "template parameters require a template")
        return self


class ValidatedQuery(Contract):
    status: Literal["approved"]
    ticket_id: Identifier
    request: QueryRequest
    normalized_sql: str
    resolved_columns: dict[Identifier, tuple[ColumnName, ...]]
    expected_columns: tuple[ColumnDescriptor, ...]
    resource_checks: tuple[Identifier, ...]

    @model_validator(mode="after")
    def verify_tables(self) -> Self:
        names = {v.table_name for v in self.request.snapshot.versions}
        check(bool(self.resolved_columns) and self.resolved_columns.keys() <= names, "unbound tables")
        return self


class RejectedQuery(Contract):
    status: Literal["rejected"]
    query_id: Identifier
    issues: Annotated[tuple[Identifier, ...], Field(min_length=1)]


class DatasetDescriptor(Contract):
    dataset_id: Identifier
    query_id: Identifier
    columns: Annotated[tuple[ColumnDescriptor, ...], Field(min_length=1)]
    grain: Identifier
    snapshot: Snapshot
    row_count: Count
    coverage: AvailabilityStatus
    warnings: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def unique_names(self) -> Self:
        check(len({c.name for c in self.columns}) == len(self.columns), "duplicate columns")
        return self


class QueryResult(DatasetDescriptor):
    rows: Annotated[tuple[dict[str, Scalar], ...], Field(max_length=10000)]
    returned_count: Count
    offset: Count
    truncated: bool
    elapsed_ms: Measure
    validation_status: Literal["verified"]

    @model_validator(mode="after")
    def validate_rows(self) -> Self:
        names = {c.name for c in self.columns}
        check(self.returned_count == len(self.rows) and self.offset + len(self.rows) <= self.row_count, "row count mismatch")
        check(self.truncated == (self.offset + len(self.rows) < self.row_count), "truncation mismatch")
        for row in self.rows:
            check(row.keys() == names, "unexpected or missing column")
            for c in self.columns:
                c.validate_cell(row[c.name])
        return self


class QueryService(Protocol):
    def validate_sql(self, request: QueryRequest) -> ValidatedQuery | RejectedQuery: ...
    def execute(self, ticket: ValidatedQuery) -> QueryResult: ...
