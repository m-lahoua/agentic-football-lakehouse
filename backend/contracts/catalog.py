from datetime import date
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .common import (CONTRACT_VERSION, AvailabilityStatus, Contract, Count, CoverageRequirement, DataScope, FieldRequirement,
                     FreshnessPolicy, Identifier, QualityStatus, Severity, SourceFormat, SourceID,
                     TableVersionRef, UTC, check)
from .gold import KPIDefinition


class SourceCapability(Contract):
    scope: DataScope
    fields: tuple[FieldRequirement, ...]
    evidence: Identifier
    basis: Literal["discovered", "verified"]


class SourceRegistration(Contract):
    source_id: SourceID
    format: SourceFormat
    connector_id: Identifier
    connector_version: Identifier
    configured_origin: Identifier
    capabilities: tuple[SourceCapability, ...]
    license: Identifier
    attribution: Identifier
    provider_lineage: Identifier
    checkpoint_strategy: Identifier
    limitations: tuple[Identifier, ...]


class RegistryEntry(Contract):
    scope: DataScope
    country_id: Identifier | None
    competition_name: Identifier
    season_label: Identifier
    format_key: Identifier
    participant_count: Count | None
    rules_evidence: Identifier | None
    source_references: tuple[Identifier, ...]


class SeasonTeamOption(Contract):
    team_id: Identifier
    name: Identifier


class SchemaColumn(Contract):
    name: Identifier
    spark_type: Identifier
    nullable: bool
    description: str


class TableDescriptor(Contract):
    table_name: Identifier
    layer: Literal["bronze", "silver", "gold", "quarantine", "catalog"]
    columns: tuple[SchemaColumn, ...]
    key: tuple[Identifier, ...]
    relationships: tuple[str, ...]
    grain: Identifier
    queryable: bool
    fingerprint: Identifier
    partitions: tuple[Identifier, ...] = ()
    version: TableVersionRef | None = None


class Finding(Contract):
    finding_id: Identifier
    rule_id: Identifier
    severity: Severity
    count: Count
    record_refs: Annotated[tuple[Identifier, ...], Field(max_length=50)]
    observed: Identifier
    expected: Identifier
    recommendation: Identifier | None = None
    resolution: Literal["open", "proposed", "quarantined", "verified_corrected", "accepted"]
    retryable: bool


class QualityReport(Contract):
    report_id: Identifier
    scope: DataScope
    stage: Identifier
    findings: tuple[Finding, ...]
    detected: Count
    corrected: Count
    rejected: Count
    status: QualityStatus
    versions: tuple[TableVersionRef, ...]
    candidate_ref: Identifier | None = None

    @model_validator(mode="after")
    def verify_resolution(self) -> Self:
        check(self.corrected <= self.detected and self.rejected <= self.detected, "invalid finding counts")
        check(not any(f.severity == "critical" and f.resolution == "open" for f in self.findings)
              or self.status == QualityStatus.BLOCKED, "unresolved critical finding")
        return self


class CoverageRecord(Contract):
    scope: DataScope
    category: Identifier
    observed_fixtures: Count
    expected_fixtures: Count | None
    eligible_results: Count
    expected_results: Count | None
    expectation_evidence: Identifier | None
    as_of: date
    matchdays_observed: Count
    matchdays_expected: Count | None
    field_eligible_counts: dict[Identifier, Count]
    source_ids: tuple[SourceID, ...]
    gaps: tuple[Identifier, ...]
    quality_report_id: Identifier | None

    @model_validator(mode="after")
    def verify_counts(self) -> Self:
        check(self.eligible_results <= self.observed_fixtures, "more results than fixtures")
        check(all(v <= self.observed_fixtures for v in self.field_eligible_counts.values()), "invalid field coverage")
        check(all(v is None for v in (self.expected_fixtures, self.expected_results, self.matchdays_expected))
              or bool(self.expectation_evidence), "expectations require evidence")
        return self


class FreshnessRecord(Contract):
    scope: DataScope
    checked_at_utc: UTC
    source_observed_at_utc: UTC | None
    source_change_token: str | None
    materialized_at_utc: UTC | None
    published_at_utc: UTC | None
    data_as_of: date | None
    policy: FreshnessPolicy
    state: Literal["fresh", "stale", "unknown"]


class PublicationManifest(Contract):
    publication_manifest_id: Identifier
    scope: DataScope
    required_tables: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    versions: Annotated[tuple[TableVersionRef, ...], Field(min_length=1)]
    categories: tuple[Identifier, ...]
    metric_ids: tuple[Identifier, ...]
    quality_report_ids: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    source_checkpoint_refs: Annotated[tuple[Identifier, ...], Field(min_length=1)]
    validated_at_utc: UTC
    as_of: date
    status: QualityStatus
    warnings: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def check_versions(self) -> Self:
        names = {v.table_name for v in self.versions}
        check(len(names) == len(self.versions), "ambiguous version")
        check(len(set(self.source_checkpoint_refs)) == len(self.source_checkpoint_refs), "duplicate checkpoint evidence")
        if self.status in (QualityStatus.PASSED, QualityStatus.WARNING):
            check(set(self.required_tables) <= names, "incomplete publication")
            check(any(n.startswith("silver.") for n in names) and any(n.startswith("gold.") for n in names), "missing layer")
        return self


class AvailabilityRequest(Contract):
    scope: DataScope
    required_data: tuple[FieldRequirement, ...]
    required_metrics: tuple[Identifier, ...]
    freshness_policy: FreshnessPolicy
    coverage_requirement: CoverageRequirement


class AvailabilityResponse(Contract):
    request: AvailabilityRequest
    status: AvailabilityStatus
    coverage: CoverageRecord
    freshness: FreshnessRecord
    available_fields: tuple[FieldRequirement, ...]
    manifest: PublicationManifest | None
    candidate_sources: tuple[SourceID, ...]
    reasons: tuple[Identifier, ...]
    warnings: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def check_readiness(self) -> Self:
        scope = self.request.scope
        check(self.coverage.scope == self.freshness.scope == scope, "inconsistent scopes")
        m, c = self.manifest, self.coverage
        if m is not None:
            check(m.scope == scope, "wrong publication scope")
            check(c.as_of == self.freshness.data_as_of == m.as_of and c.quality_report_id in m.quality_report_ids,
                  "coverage or freshness is not bound to the publication")
            if len(m.source_checkpoint_refs) > 1:
                check(self.freshness.source_change_token is None, "multi-unit freshness has no single source token")
        if self.status != AvailabilityStatus.READY:
            check(bool(self.reasons), "gap explanation required")
            return self
        check(m is not None and m.status in (QualityStatus.PASSED, QualityStatus.WARNING), "verified manifest required")
        check(self.freshness.state == "fresh", "stale data")
        check(set(self.request.required_metrics) <= set(m.metric_ids), "missing metric")
        available = {(r.category, f) for r in self.available_fields for f in r.fields}
        check(all((r.category, f) in available for r in self.request.required_data for f in r.fields), "missing fields")
        check(self.freshness.policy == self.request.freshness_policy, "freshness policy mismatch")
        check(not c.gaps and c.expected_fixtures == c.observed_fixtures, "incomplete fixture coverage")
        result_fields = {"home_goals", "away_goals", "half_time_home_goals", "half_time_away_goals"}
        needs_results = bool(self.request.required_metrics or any(f in result_fields
                             for r in self.request.required_data for f in r.fields))
        if needs_results:
            check(c.expected_results == c.eligible_results, "incomplete or unknown result coverage")
        for r in self.request.required_data:
            for f in r.fields:
                denominator = c.eligible_results if f in result_fields else c.observed_fixtures
                check(c.field_eligible_counts.get(f) == denominator, "incomplete requested field")
        return self


class ScopeReadiness(Contract):
    results: Annotated[tuple[AvailabilityResponse, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_scopes(self) -> Self:
        scopes = [r.request.scope for r in self.results]
        check(len(set(scopes)) == len(scopes), "duplicate scope assessment")
        return self

    @property
    def status(self) -> AvailabilityStatus:
        states = {r.status for r in self.results}
        return states.pop() if len(states) == 1 else AvailabilityStatus.PARTIAL


class CatalogReader(Protocol):
    def list_sources(self) -> tuple[SourceRegistration, ...]: ...
    def list_supported_scopes(self, country_id: str | None) -> tuple[RegistryEntry, ...]: ...
    def resolve_scope(self, competition_id: str, season_id: str) -> RegistryEntry | None: ...
    def list_season_teams(self, competition_id: Identifier, season_id: Identifier) -> tuple[SeasonTeamOption, ...]: ...
    def get_table_descriptor(self, table_name: str) -> TableDescriptor: ...
    def check_availability(self, request: AvailabilityRequest) -> AvailabilityResponse: ...
    def get_kpi_definitions(self) -> tuple[KPIDefinition, ...]: ...
    def get_publication_manifest(self, manifest_id: str) -> PublicationManifest: ...
    def get_quality_report(self, report_id: Identifier) -> QualityReport | None: ...


class CatalogPublisher(Protocol):
    def publish_verified_scope(self, manifest: PublicationManifest, coverage: tuple[CoverageRecord, ...],
                               freshness: FreshnessRecord, *, expected_manifest_id: Identifier | None) -> PublicationManifest: ...


def source_registrations() -> tuple[SourceRegistration, ...]:
    """Reported terms and studied scope. Deployment credentials live outside the registry."""
    scope = DataScope(competition_id="de-bundesliga-1", season_id="de-bundesliga-1:2019")
    common_fields = ("match_date", "matchday", "home_team_id", "away_team_id", "home_goals", "away_goals")
    registrations = []
    for source, fmt, origin, attribution, license_name, strategy, extra, limitation in (
        (SourceID.OPENLIGADB, SourceFormat.JSON, "api.openligadb.de", "OpenLigaDB contributors", "ODbL 1.0",
         "Compare opaque matchday change tokens, retain durable full-response bytes.",
         ("kickoff_utc", "half_time_home_goals", "half_time_away_goals"), "Optional event completeness varies."),
        (SourceID.OPENFOOTBALL_CSV, SourceFormat.CSV, "footballcsv/deutschland", "FootballCSV / OpenFootball",
         "CC0 (reported)", "Compare repository path and blob version, hash exact stored bytes.",
         (), "Date precision only. Historical fixture and outcome coverage differ."),
    ):
        capability = SourceCapability(scope=scope, fields=(FieldRequirement(category="matches", fields=common_fields + extra),),
                                      evidence="2019/20 local study", basis="verified")
        registrations.append(SourceRegistration(source_id=source, format=fmt, connector_id=source.value,
            connector_version=CONTRACT_VERSION, configured_origin=origin, capabilities=(capability,),
            license=license_name, attribution=attribution, provider_lineage=attribution,
            checkpoint_strategy=strategy, limitations=(limitation, "Upstream historical independence unverified.")))
    return tuple(registrations)


def table_descriptor(name: str) -> TableDescriptor:
    from .common import digest
    from .tables import registry
    table = registry()[name]
    layer = name.split(".", 1)[0]
    columns = tuple(SchemaColumn(name=c.name, spark_type=c.datatype, nullable=c.nullable,
                    description=c.name.replace("_", " ")) for c in table.columns)
    return TableDescriptor(table_name=name, layer=layer, columns=columns, key=table.key,
                           relationships=table.relationships, grain=table.grain, queryable=layer in ("silver", "gold"),
                           fingerprint=digest([(c.name, c.datatype, c.nullable) for c in table.columns]))
