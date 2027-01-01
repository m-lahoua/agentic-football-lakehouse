"""Manual verification of the isolated Python client's Spark Connect route."""
from datetime import timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG


with DAG("infrastructure_smoke", schedule=None, catchup=False, tags=["infrastructure"]):
    BashOperator(
        task_id="query_spark",
        bash_command="""
        set -e
        args=(--query-only)
        if [[ -n "$SMOKE_RUN_ID" ]]; then args+=(--read-run "$SMOKE_RUN_ID"); fi
        exec /opt/airflow/logs/.client/bin/python -m tools.smoke_infrastructure "${args[@]}"
        """,
        cwd="/workspace",
        env={"SMOKE_RUN_ID": "{{ dag_run.conf.get('run_id', '') }}"},
        append_env=True,
        execution_timeout=timedelta(minutes=5),
        do_xcom_push=True,
    )
