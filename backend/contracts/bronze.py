import re
from typing import Annotated, Literal, Protocol, Self
from pydantic import Field, model_validator
from .common import (Contract, Count, DataScope, Digest, ErrorInfo, Identifier, IngestionMode,
                     Positive, SourceID, UTC, check, digest, stable_id)
from .tables import table

BASE = "observation_id source_id payload_hash first_observed_at_utc:timestamp object_uri run_id"
TABLES = (
    table("bronze.api_match_observations", "native match content version", "observation_id",
          BASE + " source_match_id league_shortcut league_season league_id raw_payload_json source_update_token_raw? source_updated_at_utc:timestamp?"),
    table("bronze.csv_match_observations", "repository file version and one-based data row", "observation_id",
          BASE + " repository file_path source_file_version row_number:bigint competition_id season_id raw_row_json"),
    table("bronze.raw_reference_data", "provider entity content version", "observation_id",
          BASE + " entity_type source_identity raw_payload_json source_update_token_raw? source_updated_at_utc:timestamp?"),
    table("bronze.ingestion_manifest", "retrieved object per run", "manifest_item_id",
          "manifest_item_id run_id request_id source_id competition_id season_id mode locator object_uri source_version? object_sha256 retrieved_at_utc:timestamp byte_count:bigint record_count:bigint schema_fingerprint status error_code?"),
    table("bronze.observation_ingestions", "observation seen in one retrieval", "observation_id manifest_item_id",
          "observation_id manifest_item_id run_id observed_at_utc:timestamp", "manifest_item_id -> bronze.ingestion_manifest"),
)

NATIVE_FIELDS = {
    "openligadb": {"matchID": "source_match_id", "leagueShortcut/leagueSeason/leagueId": "season registry",
        "team1/team2.teamId/teamName": "source_entity_map", "group.groupOrderID": "matchday",
        "matchDateTime": "match_date", "matchDateTimeUTC": "kickoff_utc", "timeZoneID": "raw timezone",
        "matchIsFinished": "completed or not_finished", "lastUpdateDateTime": "source_update_token_raw",
        "matchResults[].resultTypeKind/pointsTeam1/pointsTeam2": "unique After90Minutes or HalfTime pair",
        "goals[].goalID/scoreTeam1/scoreTeam2/matchMinute/scoringTeamId": "separate goal event grain",
        "goals[].goalGetterID/goalGetterName/isPenalty/isOwnGoal/isOvertime": "nullable scorer and flags",
        "numberOfViewers/location/wikidataId": "nullable enrichment"},
    "openfootball_csv": {"Round or Matchday": "matchday", "Date": "local English %a %b %d %Y",
        "Team 1/Team 2": "verified aliases", "FT": "trimmed ASCII digits-digits or unknown/invalid"},
}


class Observation(Contract):
    observation_id: Identifier
    payload_hash: Digest
    first_observed_at_utc: UTC
    object_uri: Identifier
    run_id: Identifier


class APIObservation(Observation):
    source_id: Literal["openligadb"]
    source_match_id: Identifier
    league_shortcut: Identifier
    league_season: Identifier
    league_id: Identifier
    raw_payload_json: str
    source_update_token_raw: str | None = None
    source_updated_at_utc: UTC | None = None

    @model_validator(mode="after")
    def verify_identity(self) -> Self:
        import json
        check(self.payload_hash == digest(json.loads(self.raw_payload_json)), "wrong record hash")
        check(self.observation_id == stable_id(self.source_id, self.source_match_id, self.payload_hash), "wrong observation id")
        return self


class CSVObservation(Observation):
    source_id: Literal["openfootball_csv"]
    repository: Identifier
    file_path: Identifier
    source_file_version: Identifier
    row_number: Positive
    scope: DataScope
    raw_row_json: str

    @model_validator(mode="after")
    def verify_identity(self) -> Self:
        import json
        row = json.loads(self.raw_row_json)
        check(isinstance(row, dict) and all(isinstance(v, str) for v in row.values()), "raw CSV strings required")
        check(self.payload_hash == digest(row), "wrong row hash")
        check(self.observation_id == stable_id(self.source_id, self.repository, self.file_path,
              self.source_file_version, str(self.row_number)), "wrong observation id")
        return self


RawObservationEnvelope = Annotated[APIObservation | CSVObservation, Field(discriminator="source_id")]


class RetrievedObject(Contract):
    manifest_item_id: Identifier
    run_id: Identifier
    request_id: Identifier
    source_id: SourceID
    scope: DataScope
    mode: IngestionMode
    locator: Identifier
    source_version: Identifier | None = None
    retrieved_at_utc: UTC


class IngestionManifestItem(RetrievedObject):
    object_uri: Identifier
    object_sha256: Digest
    byte_count: Count
    record_count: Count
    schema_fingerprint: Identifier
    status: Literal["persisted", "failed"]
    error: ErrorInfo | None = None

    @model_validator(mode="after")
    def verify_status(self) -> Self:
        check((self.status == "failed") == (self.error is not None), "retrieval status/error mismatch")
        return self


class RoundCheckpointKey(Contract):
    source_id: Literal["openligadb"]
    competition_id: Identifier
    season_id: Identifier
    matchday: Positive


class FileCheckpointKey(Contract):
    source_id: Literal["openfootball_csv"]
    repository: Identifier
    file_path: Identifier


CheckpointKey = Annotated[RoundCheckpointKey | FileCheckpointKey, Field(discriminator="source_id")]


class Checkpoint(Contract):
    scope: DataScope
    checked_at_utc: UTC
    persisted_at_utc: UTC
    manifest_item_id: Identifier
    record_count: Count
    object_sha256: Digest
    status: Literal["persisted"] = "persisted"


class RoundCheckpoint(Checkpoint):
    source_id: Literal["openligadb"]
    league_shortcut: Identifier
    matchday: Positive
    change_token_raw: Identifier
    source_updated_at_utc: UTC | None = None

    @property
    def key(self) -> RoundCheckpointKey:
        return RoundCheckpointKey(source_id=self.source_id, competition_id=self.scope.competition_id,
                                  season_id=self.scope.season_id, matchday=self.matchday)

    @property
    def checkpoint_ref(self) -> str:
        return stable_id("source-checkpoint", self.source_id, self.scope.competition_id, self.scope.season_id,
                         str(self.matchday), self.change_token_raw, self.manifest_item_id, self.object_sha256)


class FileCheckpoint(Checkpoint):
    source_id: Literal["openfootball_csv"]
    repository: Identifier
    file_path: Identifier
    blob_sha: Identifier

    @property
    def key(self) -> FileCheckpointKey:
        return FileCheckpointKey(source_id=self.source_id, repository=self.repository, file_path=self.file_path)

    @property
    def checkpoint_ref(self) -> str:
        return stable_id("source-checkpoint", self.source_id, self.repository, self.file_path, self.blob_sha,
                         self.manifest_item_id, self.object_sha256)


IngestionCheckpoint = Annotated[RoundCheckpoint | FileCheckpoint, Field(discriminator="source_id")]


class IngestionResult(Contract):
    schema_version: Literal["2.0.0"] = "2.0.0"
    scope: DataScope
    mode: IngestionMode
    manifest_item_ids: tuple[Identifier, ...]
    fetched: Count
    new: Count
    changed: Count
    skipped: Count
    checkpoints: list[IngestionCheckpoint]
    warnings: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def verify_checkpoints(self) -> Self:
        if self.mode == "no_op":
            check(self.new == self.changed == 0, "no-op contains changes")
            check(not self.manifest_item_ids, "no-op contains ingestion manifests")
            check(not self.checkpoints, "no-op contains checkpoints")
        manifests = set(self.manifest_item_ids)
        units = set()
        for checkpoint in self.checkpoints:
            check((self.scope.competition_id, self.scope.season_id) ==
                  (checkpoint.scope.competition_id, checkpoint.scope.season_id), "checkpoint season mismatch")
            check(checkpoint.manifest_item_id in manifests, "missing persisted manifest")
            version = checkpoint.blob_sha if isinstance(checkpoint, FileCheckpoint) else None
            unit = (checkpoint.key, version)
            check(unit not in units, "duplicate checkpoint")
            units.add(unit)
        return self


class OpenLigaRetrieval(Contract):
    source_id: Literal["openligadb"]
    league_shortcut: Identifier
    matchday: Positive | None = None


class BronzeWriteRequest(Contract):
    retrieval: RetrievedObject
    source: Annotated[OpenLigaRetrieval | FileCheckpointKey, Field(discriminator="source_id")]
    retrieval_started_at_utc: UTC

    @model_validator(mode="after")
    def verify_retrieval(self) -> Self:
        check(self.retrieval.source_id == self.source.source_id, "retrieval source mismatch")
        check(self.retrieval.mode != "no_op", "no-op cannot persist an object")
        scope = self.retrieval.scope
        check(not (scope.date_from or scope.date_to or scope.team_ids), "acquisition requires a season scope")
        check(self.retrieval_started_at_utc <= self.retrieval.retrieved_at_utc, "reversed retrieval window")
        if isinstance(self.source, FileCheckpointKey):
            check(self.retrieval.source_version is not None, "CSV retrieval requires its blob version")
        return self


class BronzePersistenceReceipt(Contract):
    request: BronzeWriteRequest
    manifest: IngestionManifestItem
    persisted_at_utc: UTC
    matchday_counts: dict[Positive, Count] = Field(default_factory=dict)

    @model_validator(mode="after")
    def verify_persistence(self) -> Self:
        manifest = self.manifest
        check(manifest.status == "persisted", "successful manifest required")
        check(manifest.model_dump(include=set(RetrievedObject.model_fields)) == self.request.retrieval.model_dump(),
              "manifest does not match retrieval")
        check(self.persisted_at_utc >= manifest.retrieved_at_utc, "persistence predates retrieval")
        source = self.request.source
        if isinstance(source, OpenLigaRetrieval):
            check(sum(self.matchday_counts.values()) == manifest.record_count, "matchday record count mismatch")
            if source.matchday is not None:
                check(self.matchday_counts.keys() == {source.matchday}, "wrong matchday in receipt")
        else:
            check(not self.matchday_counts, "CSV receipt has matchday counts")
        return self


class BronzePersistenceError(RuntimeError):
    """Persistence did not produce a receipt. Retry only when the error permits it."""

    def __init__(self, error: ErrorInfo) -> None:
        super().__init__(error.message)
        self.error = error


class BronzeWriter(Protocol):
    """Persist exact bytes, observations, lineage and manifest, or raise BronzePersistenceError."""

    def persist(self, raw_bytes: bytes, request: BronzeWriteRequest) -> BronzePersistenceReceipt: ...


class RoundTokenWindow(Contract):
    key: RoundCheckpointKey
    token_before: Identifier
    checked_before_utc: UTC
    token_after: Identifier
    checked_after_utc: UTC


class CheckpointAdvance(Contract):
    checkpoint: IngestionCheckpoint
    receipt: BronzePersistenceReceipt
    expected: IngestionCheckpoint | None
    token_window: RoundTokenWindow | None = None

    @model_validator(mode="after")
    def verify_receipt(self) -> Self:
        checkpoint, receipt = self.checkpoint, self.receipt
        manifest, source = receipt.manifest, receipt.request.source
        check(self.expected is None or self.expected.key == checkpoint.key, "wrong expected checkpoint key")
        check(checkpoint.source_id == manifest.source_id and checkpoint.scope == manifest.scope
              and checkpoint.manifest_item_id == manifest.manifest_item_id
              and checkpoint.object_sha256 == manifest.object_sha256
              and checkpoint.persisted_at_utc == receipt.persisted_at_utc, "checkpoint does not match receipt")
        if isinstance(checkpoint, RoundCheckpoint):
            check(isinstance(source, OpenLigaRetrieval) and checkpoint.league_shortcut == source.league_shortcut
                  and receipt.matchday_counts.get(checkpoint.matchday) == checkpoint.record_count,
                  "round not covered by receipt")
            window = self.token_window
            check(window is not None and window.key == checkpoint.key
                  and window.token_before == window.token_after == checkpoint.change_token_raw
                  and window.checked_before_utc <= receipt.request.retrieval_started_at_utc
                  and manifest.retrieved_at_utc <= window.checked_after_utc == checkpoint.checked_at_utc,
                  "round token must match before and after retrieval")
        else:
            check(self.token_window is None and source == checkpoint.key and checkpoint.blob_sha == manifest.source_version
                  and checkpoint.record_count == manifest.record_count, "file not covered by receipt")
        return self


class CheckpointStoreError(RuntimeError):
    """The checkpoint store could not complete the operation."""


class CheckpointConflictError(CheckpointStoreError):
    """The stored checkpoint differs from the expected checkpoint and the proposed checkpoint."""


class SourceCheckpointCheck(Contract):
    key: CheckpointKey
    checked_at_utc: UTC
    observed_version: Identifier | None


class CheckpointStore(Protocol):
    """Save the current value and immutable evidence atomically. An exact replay preserves the current value."""

    def get_checkpoint(self, key: CheckpointKey) -> IngestionCheckpoint | None: ...
    def get_checkpoint_evidence(self, checkpoint_ref: Identifier) -> IngestionCheckpoint | None: ...

    def list_for_season(self, competition_id: Identifier, season_id: Identifier,
                        *, source_id: SourceID | None = None) -> tuple[IngestionCheckpoint, ...]: ...

    def save_checkpoint(self, advance: CheckpointAdvance) -> None: ...
    def record_source_checks(self, checks: tuple[SourceCheckpointCheck, ...]) -> None: ...


def csv_score(value: str) -> tuple[int, int] | None:
    """Blank is unknown. A malformed nonblank result requires a quality finding."""
    value = value.strip()
    if not value:
        return None
    check(re.fullmatch(r"[0-9]+-[0-9]+", value) is not None, "malformed FT")
    home, away = map(int, value.split("-"))
    check(max(home, away) <= 2147483647, "Spark score overflow")
    return home, away


def round_column(headers: tuple[str, ...]) -> int:
    normalized = [h.strip().lstrip("\ufeff").strip() for h in headers]
    candidates = [i for i, h in enumerate(normalized) if h in ("Round", "Matchday")]
    check(len(set(normalized)) == len(headers) and len(candidates) == 1, "missing or ambiguous header")
    return candidates[0]


def result_pair(results: list[dict[str, object]], kind: Literal["After90Minutes", "HalfTime"]) -> tuple[int, int] | None:
    rows = [r for r in results if r.get("resultTypeKind") == kind]
    if not rows:
        return None
    check(len(rows) == 1, "ambiguous result kind")
    home, away = rows[0].get("pointsTeam1"), rows[0].get("pointsTeam2")
    check(type(home) is int and type(away) is int and 0 <= min(home, away) and max(home, away) <= 2147483647,
          "invalid result pair")
    return home, away
