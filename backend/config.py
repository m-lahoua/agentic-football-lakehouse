"""Typed local settings and the reviewed acquisition registry."""
from functools import lru_cache
from pathlib import Path, PurePosixPath
import re
from typing import Annotated, Literal, Self
from urllib.parse import quote, urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.contracts.catalog import SourceRegistration, source_registrations
from backend.contracts.common import DataScope, SourceID

ROOT = Path(__file__).resolve().parents[1]
KEY_COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
Positive = Annotated[int, Field(gt=0)]


def object_key(value: str) -> PurePosixPath:
    if not all(KEY_COMPONENT.fullmatch(part) and not part.endswith(".") for part in value.split("/")):
        raise ValueError("Expected a portable relative object key")
    return PurePosixPath(value)


def endpoint_path(value: str, fields: tuple[str, ...]) -> None:
    if not value.startswith("/"):
        raise ValueError("Expected an absolute endpoint path")
    placeholders = []
    for part in value[1:].split("/"):
        placeholder = re.fullmatch(r"\{([A-Za-z]+)\}", part)
        if placeholder:
            placeholders.append(placeholder[1])
        else:
            object_key(part)
    if tuple(placeholders) != fields:
        raise ValueError("Unexpected path template parameters")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore",
                                      hide_input_in_errors=True, frozen=True)

    environment: Literal["development", "test"] = "development"
    working_root: Path = ROOT
    source_config_path: Path = Path("config/sources.yaml")
    lakehouse_host_root: Path = Path(".local/lakehouse")
    lakehouse_server_root: str = "/data/lakehouse"
    spark_remote: str = "sc://localhost:15002"
    spark_timezone: Literal["UTC"] = "UTC"
    spark_connect_timeout_seconds: Positive = 15
    airflow_url: str = "http://localhost:8080"
    airflow_username: str = "admin"
    airflow_password: SecretStr | None = None
    airflow_timeout_seconds: Positive = 30
    airflow_smoke_timeout_seconds: Positive = 600
    pg_host: str = "localhost"
    pg_port: Annotated[int, Field(ge=1, le=65535)] = 5432
    airflow_db_password: SecretStr | None = None
    lakehouse_db_password: SecretStr | None = None
    pg_timeout_seconds: Positive = 5
    source_connect_timeout_seconds: Positive = 5
    source_read_timeout_seconds: Positive = 30
    source_retries: Positive = 3
    source_requests_per_minute: Annotated[int, Field(gt=0, le=60)] = 30
    llm_provider: str | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    llm_key_ref: Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")] | None = None
    llm_max_tokens: Positive | None = None

    @model_validator(mode="after")
    def validate_locations(self) -> Self:
        for value, schemes in ((self.spark_remote, {"sc"}), (self.airflow_url, {"http", "https"})):
            endpoint = urlsplit(value)
            if (endpoint.scheme not in schemes or not endpoint.hostname or endpoint.username is not None
                    or endpoint.password is not None or endpoint.query or endpoint.fragment
                    or endpoint.path not in ("", "/") or endpoint.port == 0
                    or (endpoint.scheme == "sc" and not endpoint.port)):
                raise ValueError("Expected a service endpoint without credentials, path, or options")
        if not self.lakehouse_server_root.startswith("/") or self.lakehouse_server_root == "/":
            raise ValueError("Spark volume must be a dedicated absolute POSIX path")
        object_key(self.lakehouse_server_root[1:])
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", self.pg_host):
            raise ValueError("PostgreSQL host must be a hostname or IPv4 address")
        return self

    def host_path(self, key: str) -> Path:
        root = (self.working_root / self.lakehouse_host_root).resolve()
        path = root.joinpath(*object_key(key).parts).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Object path escapes the lakehouse root")
        return path

    def spark_uri(self, key: str) -> str:
        return f"file://{PurePosixPath(self.lakehouse_server_root) / object_key(key)}"

    def table_key(self, name: str) -> str:
        from backend.contracts.tables import registry

        if name not in registry():
            raise ValueError(f"Unknown logical table: {name}")
        return name.replace(".", "/")

    def postgres_dsn(self, database: Literal["airflow", "lakehouse"]) -> SecretStr:
        password = {"airflow": self.airflow_db_password, "lakehouse": self.lakehouse_db_password}[database]
        if password is None or not password.get_secret_value():
            raise ValueError(f"Missing {database} database password")
        user = quote(database, safe="")
        secret = quote(password.get_secret_value(), safe="")
        return SecretStr(f"postgresql://{user}:{secret}@{self.pg_host}:{self.pg_port}/{database}"
                         f"?connect_timeout={self.pg_timeout_seconds}")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    scope: DataScope
    allowed_hosts: tuple[str, ...]
    connect_timeout_seconds: Positive
    read_timeout_seconds: Positive
    retries: Positive
    requests_per_minute: Annotated[int, Field(gt=0, le=60)]
    respect_retry_after: Literal[True]


class OpenLigaDBConfig(SourceConfig):
    source_id: Literal["openligadb"]
    base_url: Literal["https://api.openligadb.de"]
    discovery_path: str
    season_discovery_path: str
    season_path: str
    matchday_path: str
    checkpoint_path: str
    league_shortcut: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$")]
    native_season: Annotated[str, Field(pattern=r"^[0-9]{4}$")]
    native_league_id: Annotated[str, Field(pattern=r"^[0-9]+$")]
    live_min_interval_seconds: Annotated[int, Field(ge=60)]
    license_url: Literal["https://openligadb.de/en/license"]
    terms_url: Literal["https://openligadb.de/en/terms-of-use"]

    @model_validator(mode="after")
    def verify_templates(self) -> Self:
        season = ("leagueShortcut", "leagueSeason")
        endpoint_path(self.discovery_path, ())
        endpoint_path(self.season_discovery_path, ("season",))
        endpoint_path(self.season_path, season)
        endpoint_path(self.matchday_path, (*season, "groupOrderId"))
        endpoint_path(self.checkpoint_path, (*season, "groupOrderId"))
        return self


class FootballCSVConfig(SourceConfig):
    source_id: Literal["openfootball_csv"]
    api_base_url: Literal["https://api.github.com"]
    raw_base_url: Literal["https://raw.githubusercontent.com"]
    repository: Literal["footballcsv/deutschland"]
    upstream_repository: Literal["openfootball/deutschland"]
    repository_path: str
    tree_path: str
    contents_path: str
    seed_csv_path: str
    token_env: Literal["GITHUB_TOKEN"]

    @model_validator(mode="after")
    def verify_path(self) -> Self:
        if object_key(self.seed_csv_path).suffix != ".csv":
            raise ValueError("Expected a repository-relative CSV path")
        prefix = f"/repos/{self.repository}"
        if self.repository_path != prefix or any(not path.startswith(prefix + "/")
                                                for path in (self.tree_path, self.contents_path)):
            raise ValueError("GitHub path is outside the registered repository")
        endpoint_path(self.tree_path, ("ref",))
        endpoint_path(self.contents_path, ("path",))
        return self


Source = Annotated[OpenLigaDBConfig | FootballCSVConfig, Field(discriminator="source_id")]


class Sources(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sources: tuple[Source, ...]

    @model_validator(mode="after")
    def verify_sources(self) -> Self:
        ids = [SourceID(source.source_id) for source in self.sources]
        if len(ids) != len(set(ids)) or set(ids) != set(SourceID):
            raise ValueError("Each registered source must appear exactly once")
        for source in self.sources:
            registration = self.registration(SourceID(source.source_id))
            if source.scope not in {record.scope for record in registration.capabilities}:
                raise ValueError("Source seed is outside its reviewed scope")
            urls = ((source.base_url,) if isinstance(source, OpenLigaDBConfig)
                    else (source.api_base_url, source.raw_base_url))
            if set(source.allowed_hosts) != {urlsplit(url).hostname for url in urls}:
                raise ValueError("Host allowlist does not match the registered endpoints")
        return self

    def registration(self, source_id: SourceID) -> SourceRegistration:
        return next(registration for registration in source_registrations()
                    if registration.source_id == source_id)


def load_sources(path: Path | None = None) -> Sources:
    import json

    import yaml

    class UniqueKeysLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            self.flatten_mapping(node)
            values = super().construct_mapping(node, deep=deep)
            if len(values) != len(node.value):
                raise ValueError("Duplicate key in source registry")
            return values

    if path is None:
        settings = get_settings()
        path = settings.working_root / settings.source_config_path
    with path.open(encoding="utf-8") as stream:
        values = yaml.load(stream, Loader=UniqueKeysLoader)
    return Sources.model_validate_json(json.dumps(values), strict=True)
