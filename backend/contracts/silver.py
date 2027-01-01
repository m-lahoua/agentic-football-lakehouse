from datetime import date
from typing import Literal, Self
from pydantic import model_validator
from .common import (Contract, Count, Digest, Identifier, MatchStatus, Positive, QualityStatus,
                     ScoreType, SourceID, UTC, check)
from .tables import table

TABLES = (
    table("silver.countries", "registered country or area", "country_id", "country_id name area_code?"),
    table("silver.competitions", "registered competition", "competition_id",
          "competition_id country_id? canonical_name competition_type format_key", "country_id -> silver.countries"),
    table("silver.seasons", "registered edition", "season_id",
          "season_id competition_id season_start_year:int season_label start_date:date? end_date:date? season_status format_key expected_team_count:bigint? expected_match_count:bigint? expected_matchday_count:bigint? expectation_evidence? win_points:int? draw_points:int? loss_points:int? ranking_rule_id? rules_evidence?",
          "competition_id -> silver.competitions"),
    table("silver.teams", "immutable club registry entry", "team_id", "team_id canonical_name country_id? entity_type wikidata_id?", "country_id -> silver.countries"),
    table("silver.season_teams", "verified participant", "season_id team_id", "season_id team_id evidence verified_at_utc:timestamp?", "team_id -> silver.teams", "season_id -> silver.seasons"),
    table("silver.matches", "canonical directed fixture", "match_id",
          "match_id competition_id season_id home_team_id away_team_id fixture_discriminator? matchday:int? match_date:date? kickoff_utc:timestamp? date_precision status score_type? home_goals:int? away_goals:int? half_time_home_goals:int? half_time_away_goals:int? record_quality_status result_quality_status goal_event_quality_status content_hash materialized_at_utc:timestamp",
          "season_id -> silver.seasons", "both opponents -> silver.season_teams"),
    table("silver.source_entity_map", "scoped provider identity", "source_id entity_type source_identity alias_scope",
          "source_id entity_type source_identity alias_scope canonical_id native_id? original_name? mapping_status method evidence mapping_version reviewed_at_utc:timestamp?"),
    table("silver.match_source_lineage", "observation supporting fixture", "match_id observation_id",
          "match_id observation_id source_id native_match_id? source_file_path? source_file_version? row_number:bigint? selected_fields:array<string> reconciliation_status conflict_ref? observed_at_utc:timestamp",
          "match_id -> silver.matches", "observation_id -> bronze observations"),
    table("silver.goal_events", "source event in fixture", "match_id source_id source_goal_id",
          "match_id source_id source_goal_id scoring_team_id? minute:int? cumulative_home_goals:int? cumulative_away_goals:int? scorer_id? scorer_name? is_penalty:boolean? is_own_goal:boolean? is_overtime:boolean? event_quality_status finding_ids:array<string> observation_id", "match_id -> silver.matches"),
    table("quarantine.records", "quality finding against retained evidence", "finding_id",
          "finding_id run_id competition_id season_id record_ref rule_id severity diagnostic expected? observed? action resolution_status detected_at_utc:timestamp resolved_at_utc:timestamp?"),
)

RULES = {
    "unique_native": "Distinct native identity within content version",
    "unique_fixture": "One match per verified ordered pair and slot",
    "membership": "Distinct teams registered in the specified competition-season",
    "date_precision": "Local date preserved independently of exact UTC kickoff",
    "result_kind": "Exactly one valid appropriate final result",
    "score_pair": "Nonnegative integer pair, both known or both null",
    "half_time": "Optional verified pair bounded by full-time score",
    "alias_review": "Explicit scoped and reviewed identity evidence",
    "conflict": "Block unresolved conflicting scores or dates and retain lineage",
    "schema_drift": "Review missing fields, conflicting headers or unsafe casts",
    "event_sequence": "Unique event, participating scorer team, cumulative increment and final score agreement",
}


class Match(Contract):
    match_id: Identifier
    competition_id: Identifier
    season_id: Identifier
    home_team_id: Identifier
    away_team_id: Identifier
    fixture_discriminator: Identifier | None = None
    matchday: Positive | None = None
    match_date: date | None = None
    kickoff_utc: UTC | None = None
    date_precision: Literal["unknown", "date", "timestamp"]
    status: MatchStatus
    score_type: ScoreType | None = None
    home_goals: Count | None = None
    away_goals: Count | None = None
    half_time_home_goals: Count | None = None
    half_time_away_goals: Count | None = None
    record_quality_status: QualityStatus
    result_quality_status: QualityStatus
    goal_event_quality_status: QualityStatus
    content_hash: Digest
    materialized_at_utc: UTC

    @property
    def eligible(self) -> bool:
        return (self.status == MatchStatus.COMPLETED and self.score_type == ScoreType.AFTER_90_MINUTES
                and self.home_goals is not None and self.match_date is not None
                and self.result_quality_status in (QualityStatus.PASSED, QualityStatus.WARNING)
                and self.record_quality_status in (QualityStatus.PASSED, QualityStatus.WARNING))

    @model_validator(mode="after")
    def verify_result(self) -> Self:
        check(self.home_team_id != self.away_team_id, "identical opponents")
        check((self.kickoff_utc is not None) == (self.date_precision == "timestamp"), "kickoff precision")
        check((self.match_date is None) == (self.date_precision == "unknown"), "local date precision")
        for home, away in [(self.home_goals, self.away_goals), (self.half_time_home_goals, self.half_time_away_goals)]:
            check((home is None) == (away is None), "incomplete score pair")
            check(all(v is None or v <= 2147483647 for v in (home, away)), "Spark score overflow")
        if self.half_time_home_goals is not None and self.home_goals is not None:
            check(self.half_time_home_goals <= self.home_goals and self.half_time_away_goals <= self.away_goals,
                  "invalid half-time evidence: quarantine optional pair before publishing")
        if self.status == MatchStatus.COMPLETED and self.home_goals is None:
            check(self.result_quality_status == QualityStatus.BLOCKED, "missing completed score must be blocked")
        return self


class GoalEvent(Contract):
    match_id: Identifier
    source_id: SourceID
    source_goal_id: Identifier
    scoring_team_id: Identifier | None
    minute: Count | None
    cumulative_home_goals: Count | None
    cumulative_away_goals: Count | None
    scorer_id: Identifier | None
    scorer_name: Identifier | None
    is_penalty: bool | None
    is_own_goal: bool | None
    is_overtime: bool | None
    event_quality_status: QualityStatus
    finding_ids: tuple[Identifier, ...]
    observation_id: Identifier

    def agrees_with_result(self, match: Match, previous: tuple[int, int]) -> bool:
        """Check an ordered event against the previous accepted score and a verified final."""
        if self.match_id != match.match_id or not match.eligible:
            return False
        if self.scoring_team_id not in (match.home_team_id, match.away_team_id):
            return False
        home, away = previous
        expected = (home + int(self.scoring_team_id == match.home_team_id),
                    away + int(self.scoring_team_id == match.away_team_id))
        return ((self.cumulative_home_goals, self.cumulative_away_goals) == expected and
                expected[0] <= match.home_goals and expected[1] <= match.away_goals)
