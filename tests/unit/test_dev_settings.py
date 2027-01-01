from pathlib import Path
import subprocess
import sys
from unittest.mock import mock_open, patch

import pytest
import psycopg
import yaml
from pydantic import ValidationError

from backend.config import ROOT, Settings, load_sources
from backend.contracts.common import SourceID
from tools.smoke_infrastructure import check_postgres


def test_import_does_not_start_services():
    subprocess.run([sys.executable, "-c",
                    "import sys; import backend.config, backend.lakehouse.spark; "
                    "assert 'pyspark' not in sys.modules and 'psycopg' not in sys.modules"],
                   check=True)


def test_paths_and_dsn():
    settings = Settings(_env_file=None, lakehouse_db_password="a@b/c%")
    assert settings.spark_remote == "sc://localhost:15002"
    assert settings.host_path("raw/fixture.json") == ROOT / ".local/lakehouse/raw/fixture.json"
    assert settings.spark_uri(settings.table_key("silver.matches")) == "file:///data/lakehouse/silver/matches"
    assert "a%40b%2Fc%25" in settings.postgres_dsn("lakehouse").get_secret_value()
    assert "a@b/c%" not in repr(settings)
    for value in ("../foo", "raw/../../foo", "raw//fixture", "raw/%2e%2e/fixture", "C:/raw", "/tmp", "raw\\x"):
        with pytest.raises(ValueError):
            settings.spark_uri(value)
        with pytest.raises(ValueError):
            settings.host_path(value)
    with pytest.raises(ValueError):
        settings.table_key("silver.unknown")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, spark_remote="sc://bad.example:15002?token=secret")


def test_source_registry_seeds():
    config = load_sources()
    api, csv = config.sources
    assert (api.league_shortcut, api.native_season, api.native_league_id) == ("bl1", "2019", "4362")
    assert csv.seed_csv_path == "2010s/2019-20/de.1.csv"
    assert api.scope == csv.scope == config.registration(SourceID.OPENLIGADB).capabilities[0].scope
    assert config.registration(SourceID.OPENFOOTBALL_CSV).license == "CC0 (reported)"


@pytest.mark.parametrize("change", [
    lambda rows: rows.append(rows[0]),
    lambda rows: rows[0].update(source_id="other"),
    lambda rows: rows[0].update(allowed_hosts=["evil.example"]),
    lambda rows: rows[0].update(native_league_id=4362),
    lambda rows: rows[0].update(season_path="/bad"),
    lambda rows: rows[0]["scope"].update(season_id="de-bundesliga-1:2020"),
    lambda rows: rows[1].update(seed_csv_path="../private.csv"),
    lambda rows: rows[1].update(checkpoint="not configuration"),
])
def test_reject_invalid_registry(change):
    config = yaml.safe_load((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))
    change(config["sources"])
    with patch.object(Path, "open", mock_open(read_data=yaml.safe_dump(config))):
        with pytest.raises(ValidationError):
            load_sources(Path("invalid.yaml"))


def test_reject_duplicate_yaml_key():
    with patch.object(Path, "open", mock_open(read_data="sources: []\nsources: []\n")):
        with pytest.raises(ValueError, match="Duplicate key"):
            load_sources(Path("invalid.yaml"))


def test_postgres_failure_hides_driver_connection_details():
    settings = Settings(_env_file=None, airflow_db_password="test-only-password")
    with patch.object(psycopg, "connect", side_effect=psycopg.OperationalError("test-only-password")):
        with pytest.raises(RuntimeError, match="PostgreSQL check failed for airflow") as error:
            check_postgres(settings)
    assert "test-only-password" not in str(error.value)
    assert error.value.__suppress_context__
