from typing import Literal
from .common import Contract, Identifier
from .tables import table

SCOPE = "competition_id season_id"
TEAM = SCOPE + " team_id"
CUTOFF = "as_of_date:date"
COUNTS = "matches_played:bigint wins:bigint draws:bigint losses:bigint goals_for:bigint goals_against:bigint"
RATES = "win_rate:double? goals_per_match:double? points_per_match:double?"
TABLES = (
    table("gold.team_match_facts", "one team perspective per eligible match", "match_id team_id",
          TEAM + " match_id match_date:date matchday:int? opponent_team_id venue goals_for:int goals_against:int outcome clean_sheet:boolean points_earned:int? half_time_goals_for:int? half_time_goals_against:int?", "match_id -> silver.matches", "team_id -> silver.teams"),
    table("gold.team_performance", "team aggregate through inclusive cutoff", TEAM + " as_of_date",
          f"{TEAM} {CUTOFF} {COUNTS} goal_difference:bigint clean_sheets:bigint points:bigint? {RATES} clean_sheet_rate:double?", "team_id + season_id -> silver.season_teams"),
    table("gold.league_statistics", "distinct eligible fixtures through cutoff", SCOPE + " as_of_date",
          f"{SCOPE} {CUTOFF} matches_played:bigint total_goals:bigint home_wins:bigint away_wins:bigint draws:bigint home_win_rate:double? away_win_rate:double? draw_rate:double? league_scoring_average:double?", "season_id -> silver.seasons"),
    table("gold.league_standings", "sporting standings per team at cutoff", TEAM + " as_of_date",
          f"{TEAM} {CUTOFF} {COUNTS} goal_difference:bigint points:bigint? rank:int? ranking_rule_id? ranking_basis", "team_id + season_id -> silver.season_teams"),
    table("gold.home_away_performance", "team and venue at cutoff", TEAM + " venue as_of_date",
          f"{TEAM} venue {CUTOFF} {COUNTS} points:bigint? {RATES}", "team_id + season_id -> silver.season_teams"),
    table("gold.team_form", "last N eligible team matches at cutoff", TEAM + " as_of_date window_n",
          f"{TEAM} {CUTOFF} window_n:int actual_n:int outcome_sequence:array<string> form_points:bigint? form_goals_for:bigint form_goals_against:bigint", "team_id + season_id -> silver.season_teams"),
    table("gold.scoring_statistics", "league per local calendar day", SCOPE + " bucket_start",
          SCOPE + " bucket_start:date matches_played:bigint total_goals:bigint league_scoring_average:double?", "season_id -> silver.seasons"),
)


class KPIDefinition(Contract):
    metric_id: Identifier
    name: str
    description: str
    formula: str
    grain: Literal["team", "league", "team_or_league"]
    unit: str
    source_table: str
    required_fields: tuple[str, ...]
    eligibility: str = "Completed match, verified after-90-minute score and eligible record/result quality."
    denominator: str
    null_policy: str = "Unknown prerequisite or zero denominator yields null. Report eligible count on partial inputs."
    decimals: Literal[0, 2]
    prerequisite: str | None = None
    dimensions: tuple[str, ...]


def metric(key: str, formula: str, fields: str, *, grain="team", unit="count",
           denominator="none", prerequisite=None) -> KPIDefinition:
    league = grain == "league"
    return KPIDefinition(metric_id=key, name=key.replace("_", " ").title(), description=formula,
        formula=formula, grain=grain, unit=unit, source_table="silver.matches" if league else "gold.team_match_facts",
        required_fields=tuple(fields.split()), denominator=denominator, prerequisite=prerequisite,
        decimals=2 if unit in ("percent", "goals/match", "points/match", "percentage points") else 0,
        dimensions=("competition_id", "season_id", "match_date") + (() if league else ("team_id", "venue")))


KPI_REGISTRY = {m.metric_id: m for m in (
    metric("matches_played", "Count distinct match_id per league or one team fact per eligible match", "match_id team_id", grain="team_or_league"),
    *(metric(key, f"Count team matches with outcome {value}", "outcome") for key, value in
      [("wins", "win"), ("draws", "draw"), ("losses", "loss")]),
    *(metric(key, f"Sum {key} across eligible team facts", key, unit="goals") for key in ("goals_for", "goals_against")),
    metric("total_goals", "Sum home_goals + away_goals once per match", "home_goals away_goals", grain="league", unit="goals"),
    metric("goal_difference", "Sum goals_for minus sum goals_against", "goals_for goals_against", unit="goals"),
    metric("clean_sheets", "Count team facts conceding zero", "clean_sheet"),
    metric("win_rate", "100 × wins / matches_played", "outcome", unit="percent", denominator="eligible team matches"),
    metric("goals_per_match", "Sum goals_for / matches_played", "goals_for", unit="goals/match", denominator="eligible team matches"),
    metric("clean_sheet_rate", "100 × clean_sheets / matches_played", "clean_sheet", unit="percent", denominator="eligible team matches"),
    metric("points", "Sum sporting points earned", "points_earned", unit="points", prerequisite="verified season scoring rule"),
    metric("points_per_match", "Sum sporting points / matches_played", "points_earned", unit="points/match", denominator="eligible team matches", prerequisite="verified season scoring rule"),
    metric("league_scoring_average", "total_goals / matches_played", "home_goals away_goals", grain="league", unit="goals/match", denominator="distinct eligible fixtures"),
    *(metric(key, f"100 × count({condition}) / matches_played", "home_goals away_goals", grain="league", unit="percent",
             denominator="distinct eligible fixtures") for key, condition in
      [("home_win_rate", "home_goals > away_goals"), ("away_win_rate", "home_goals < away_goals"), ("draw_rate", "home_goals = away_goals")]),
    metric("home_advantage", "Home win rate minus away win rate", "home_goals away_goals", grain="league", unit="percentage points", denominator="distinct eligible fixtures"),
    metric("recent_form", "Last N eligible outcomes by verified chronology with actual_n and nullable form points",
           "match_date outcome points_earned", unit="sequence"),
    metric("league_standings", "Sporting rank under edition-specific scoring and tiebreak rules",
           "points_earned goals_for goals_against", unit="rank", prerequisite="verified scoring and ranking rules"),
)}


def ratio(numerator: int | None, denominator: int, *, percentage: bool = False) -> float | None:
    return None if numerator is None or denominator == 0 else numerator * (100 if percentage else 1) / denominator
