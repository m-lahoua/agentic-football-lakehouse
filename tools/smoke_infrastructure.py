"""Exercise the real infrastructure with isolated, restartable scratch data."""
import argparse
from uuid import UUID, uuid4

from backend.config import Settings, get_settings
from backend.lakehouse.spark import spark_session

EXPECTED_SPARK = "4.3.0"
EXPECTED_WORKER_PYTHON = "3.14.11"
SUCCESS_MESSAGE = "Spark Connect returned 42 and all requested checks passed."


def check_postgres(settings: Settings) -> None:
    import psycopg

    for name in ("airflow", "lakehouse"):
        try:
            with psycopg.connect(settings.postgres_dsn(name).get_secret_value()) as connection:
                row = connection.execute("""
                    SELECT current_database(), current_user, current_setting('server_version_num')::int,
                           has_database_privilege(current_user, %s, 'CONNECT')
                """, ("lakehouse" if name == "airflow" else "airflow",)).fetchone()
        except psycopg.Error as error:
            # Driver traceback frames can include the unredacted connection string.
            raise RuntimeError(f"PostgreSQL check failed for {name} at {settings.pg_host}:{settings.pg_port}"
                               f" ({type(error).__name__})") from None
        assert row == (name, name, 180007, False), f"Unexpected PostgreSQL metadata for {name}: {row}"


def check_spark(spark) -> None:
    from pyspark.sql.functions import udf

    assert spark.version == EXPECTED_SPARK, spark.version
    assert spark.conf.get("spark.sql.session.timeZone") == "UTC"
    assert spark.sql("SELECT 40 + 2 AS answer").first().answer == 42
    assert spark.range(3).count() == 3

    def worker_probe(value):
        import sys

        return value + 41, sys.version.split()[0]

    probe = udf(worker_probe, "struct<answer:int,python_version:string>", useArrow=False)
    result = spark.range(1, 2).select(probe("id").alias("probe")).first().probe
    assert result.answer == 42 and result.python_version == EXPECTED_WORKER_PYTHON, result
    print(f"Spark worker executed a Python UDF on CPython {result.python_version}.", flush=True)


def scratch_uri(settings: Settings, run_id: UUID) -> str:
    return settings.spark_uri(f"test/infrastructure/{run_id.hex}/numbers")


def check_persisted(spark, uri: str) -> None:
    assert [(r.id, r.score, r.note) for r in spark.read.format("delta").load(uri).sort("id").collect()] == [
        (1, 42, None), (2, 7, "evolved"), (3, 9, "compaction")
    ]
    initial = spark.sql(f"SELECT id, score FROM delta.`{uri}` VERSION AS OF 0").collect()
    assert [(r.id, r.score) for r in initial] == [(1, 1)]


def exercise_delta(spark, uri: str) -> None:
    table = f"delta.`{uri}`"
    spark.sql("SELECT 1 AS id, 1 AS score").write.format("delta").mode("error").save(uri)
    spark.sql(f"""
        MERGE INTO {table} AS target
        USING (SELECT 1 AS id, 42 AS score) AS source
        ON target.id = source.id WHEN MATCHED THEN UPDATE SET target.score = source.score
    """).collect()
    for row_id, score, note in ((2, 7, "evolved"), (3, 9, "compaction")):
        row = spark.createDataFrame([(row_id, score, note)], "id INT, score INT, note STRING")
        row.write.format("delta").option("mergeSchema", "true").mode("append").save(uri)
    spark.sql(f"OPTIMIZE {table}").collect()
    history = spark.sql(f"DESCRIBE HISTORY {table}").collect()
    assert {"WRITE", "MERGE", "OPTIMIZE"} <= {r.operation for r in history}
    compacted = next(r.operationMetrics for r in history if r.operation == "OPTIMIZE")
    assert int(compacted["numRemovedFiles"]) > int(compacted["numAddedFiles"])
    check_persisted(spark, uri)


def check_airflow(settings: Settings, run_id: UUID | None) -> None:
    import time

    import httpx

    if settings.airflow_password is None:
        raise ValueError("Missing local Airflow admin password")
    with httpx.Client(base_url=settings.airflow_url, timeout=settings.airflow_timeout_seconds) as client:
        response = client.post("/auth/token", json={"username": settings.airflow_username,
                               "password": settings.airflow_password.get_secret_value()})
        response.raise_for_status()
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        deadline = time.monotonic() + settings.airflow_smoke_timeout_seconds
        dag = "/api/v2/dags/infrastructure_smoke"
        while time.monotonic() < deadline:
            response = client.get(dag)
            if response.status_code != 404:
                response.raise_for_status()
                break
            time.sleep(2)
        else:
            raise TimeoutError("Airflow DAG processor did not register infrastructure_smoke")
        client.patch(dag, json={"is_paused": False}).raise_for_status()
        dag_run_id = f"infra-{uuid4().hex}"
        print(f"Airflow smoke run: {dag_run_id}", flush=True)
        response = client.post(f"{dag}/dagRuns", json={"dag_run_id": dag_run_id, "logical_date": None,
                               "conf": {"run_id": str(run_id)} if run_id else {}})
        response.raise_for_status()
        run = f"{dag}/dagRuns/{dag_run_id}"
        while time.monotonic() < deadline:
            try:
                response = client.get(run)
                response.raise_for_status()
                state = response.json()["state"]
                if state == "success":
                    result = client.get(f"{run}/taskInstances/query_spark/xcomEntries/return_value")
                    result.raise_for_status()
                    assert result.json()["value"] == SUCCESS_MESSAGE
                    return
                if state == "failed":
                    raise RuntimeError(f"Airflow smoke DAG failed: {dag_run_id}")
            except httpx.TransportError:
                # Only retry reads. Submitting the run again could start a second task.
                pass
            time.sleep(2)
        raise TimeoutError(f"Airflow smoke DAG exceeded wait budget: {dag_run_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-only", action="store_true", help="Check Spark from the isolated Airflow client")
    parser.add_argument("--read-run", type=UUID, help="Verify a previous run after restarting Spark")
    parser.add_argument("--airflow", action="store_true", help="Trigger Airflow and verify the scratch Delta read")
    args = parser.parse_args()
    settings = get_settings()
    if not args.query_only:
        check_postgres(settings)
    run_id = args.read_run or (None if args.query_only else uuid4())
    if run_id:
        print(f"Infrastructure run: {run_id}", flush=True)
    with spark_session(settings) as spark:
        check_spark(spark)
        if run_id:
            uri = scratch_uri(settings, run_id)
            if args.read_run:
                check_persisted(spark, uri)
            else:
                exercise_delta(spark, uri)
    if args.airflow:
        check_airflow(settings, run_id)
    print(SUCCESS_MESSAGE, flush=True)


if __name__ == "__main__":
    main()
