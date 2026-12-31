import re
from typing import Annotated, Literal, Self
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


class IngestionManifestItem(Contract):
    manifest_item_id: Identifier
    run_id: Identifier
    request_id: Identifier
    source_id: SourceID
    scope: DataScope
    mode: IngestionMode
    locator: Identifier
    object_uri: Identifier
    source_version: Identifier | None = None
    object_sha256: Digest
    retrieved_at_utc: UTC
    byte_count: Count
    record_count: Count
    schema_fingerprint: Identifier
    status: Literal["persisted", "failed"]
    error: ErrorInfo | None = None

    @model_validator(mode="after")
    def verify_status(self) -> Self:
        check((self.status == "failed") == (self.error is not None), "retrieval status/error mismatch")
        return self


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


class FileCheckpoint(Checkpoint):
    source_id: Literal["openfootball_csv"]
    repository: Identifier
    file_path: Identifier
    blob_sha: Identifier


IngestionCheckpoint = Annotated[RoundCheckpoint | FileCheckpoint, Field(discriminator="source_id")]


class IngestionResult(Contract):
    scope: DataScope
    mode: IngestionMode
    manifest_item_ids: tuple[Identifier, ...]
    fetched: Count
    new: Count
    changed: Count
    skipped: Count
    checkpoint: IngestionCheckpoint
    warnings: tuple[Identifier, ...] = ()

    @model_validator(mode="after")
    def verify_checkpoint(self) -> Self:
        check(self.scope == self.checkpoint.scope, "checkpoint scope mismatch")
        if self.mode == "no_op":
            check(self.new == self.changed == 0, "no-op contains changes")
        else:
            check(self.checkpoint.manifest_item_id in self.manifest_item_ids, "missing persisted manifest")
        return self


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
