"""Load the checked-in synthetic fixture rows into isolated Delta paths."""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from backend.config import ROOT, Settings, get_settings
from backend.contracts.tables import Table, registry
from backend.lakehouse.spark import spark_session

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

FIXTURES = ROOT / "tests/fixtures"
CORE_TABLES = ("silver.matches", "silver.teams", "gold.team_match_facts",
               "gold.team_performance", "gold.league_statistics")


def fixture_rows(table: Table) -> list[dict]:
    parts = table.name.split(".")
    relative = "silver/quarantine.json" if table.name == "quarantine.records" else "/".join(parts) + ".json"
    path = FIXTURES / relative
    if not path.is_file():
        return []
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row in rows:
        for column in table.columns:
            value = row[column.name]
            if value is not None and column.datatype == "date":
                row[column.name] = date.fromisoformat(value)
            if value is not None and column.datatype == "timestamp":
                row[column.name] = datetime.fromisoformat(value)
    return rows


def fixture_uri(settings: Settings, run_id: UUID, name: str) -> str:
    return settings.spark_uri(f"test/fixtures/{run_id.hex}/{settings.table_key(name)}")


def register_fixtures(spark: "SparkSession", settings: Settings, run_id: UUID, names: tuple[str, ...],
                      *, contract_names: bool = False) -> dict[str, str]:
    qualified = {}
    for name in names:
        schema, table = name.split(".")
        database = schema if contract_names else f"fixture_{run_id.hex}_{schema}"
        identifier = f"{database}.{table}"
        uri = fixture_uri(settings, run_id, name)
        if spark.catalog.tableExists(identifier):
            # Read only known scratch registrations. Never replace a table or repoint its metadata.
            registered = spark.sql(f"DESCRIBE DETAIL {identifier}").first().location
            if registered.removeprefix("file:").lstrip("/") != uri.removeprefix("file:").lstrip("/"):
                raise ValueError(f"Refusing to replace existing table {identifier}")
        else:
            database_uri = settings.spark_uri(f"test/fixtures/{run_id.hex}/namespaces/{schema}")
            spark.sql(f"CREATE SCHEMA IF NOT EXISTS {database} LOCATION '{database_uri}'").collect()
            spark.sql(f"CREATE TABLE {identifier} USING DELTA LOCATION '{uri}'").collect()
        qualified[name] = identifier
    return qualified


def load_fixtures(spark: "SparkSession", settings: Settings, run_id: UUID, names: tuple[str, ...]) -> None:
    tables = registry()
    for name in names:
        table = tables[name]
        spark.createDataFrame(fixture_rows(table), table.schema).write.format("delta").mode("error").save(
            fixture_uri(settings, run_id, name)
        )


def verify_fixtures(spark: "SparkSession", qualified: dict[str, str]) -> None:
    matches = qualified["silver.matches"]
    eligible = spark.sql(f"""
        SELECT match_id, home_goals, away_goals FROM {matches}
        WHERE status = 'completed' AND score_type = 'after_90_minutes'
          AND record_quality_status IN ('passed', 'warning')
          AND result_quality_status IN ('passed', 'warning') AND match_date <= DATE '2030-04-10'
    """).collect()
    assert len(eligible) == 2 and sum(r.home_goals + r.away_goals for r in eligible) == 3
    future = spark.sql(f"SELECT match_id FROM {matches} WHERE match_date = DATE '2030-04-15'").collect()
    assert len(future) == 1 and future[0].match_id not in {r.match_id for r in eligible}

    facts = spark.table(qualified["gold.team_match_facts"]).collect()
    assert len(facts) == 4 and {r.match_id for r in facts} == {r.match_id for r in eligible}
    assert sum(r.goals_for for r in facts) == sum(r.goals_against for r in facts) == 3
    teams = {r.team_id: r.canonical_name for r in spark.table(qualified["silver.teams"]).collect()}
    expected = {"Beacon Athletic": (2, 4, 2, 1, 1), "Quay Town": (2, 1, 1, 2, 1)}
    actual = {teams[r.team_id]: (r.matches_played, r.points, r.goals_for, r.goals_against, r.clean_sheets)
              for r in spark.table(qualified["gold.team_performance"]).collect()}
    assert actual == expected
    assert {teams[r.team_id] for r in facts} == expected.keys()
    totals = spark.table(qualified["gold.league_statistics"]).collect()
    assert [(r.matches_played, r.total_goals, r.home_wins, r.draws) for r in totals] == [(2, 3, 1, 1)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--existing-run", type=UUID, help="Register previously loaded fixture paths without writing data")
    parser.add_argument("--contract-names", action="store_true",
                        help="Use qualified names such as silver.matches. Fails on conflicting registrations.")
    args = parser.parse_args()
    settings = get_settings()
    run_id = args.existing_run or uuid4()
    names = tuple(name for name in registry() if name.split(".")[0] in ("silver", "gold", "quarantine"))
    print(f"Fixture run: {run_id}", flush=True)
    with spark_session(settings) as spark:
        if args.existing_run is None:
            load_fixtures(spark, settings, run_id, names)
        qualified = register_fixtures(spark, settings, run_id, names, contract_names=args.contract_names)
        verify_fixtures(spark, qualified)
    print("Verified fixture tables: " + ", ".join(qualified.values()))


if __name__ == "__main__":
    main()
