"""Manually load a TLC file month, then build and test the dbt models."""

from datetime import datetime, timedelta, timezone

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param


with DAG(
    dag_id="green_taxi_monthly",
    description="Load one monthly Green Taxi file into Snowflake and build dbt models",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=1)},
    params={
        "month": Param(
            "2026-07",
            type="string",
            pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$",
            title="TLC file month",
            description="Published file month in YYYY-MM format, for example 2026-07",
        )
    },
    tags=["nyc-taxi", "snowflake", "dbt"],
) as dag:
    # Pass the month through an environment variable and quote it in the shell.
    ingest_month = BashOperator(
        task_id="ingest_month",
        bash_command='/opt/taxi/.venv/bin/python scripts/ingest_green_trips.py "$TLC_MONTH" --load',
        cwd="/opt/taxi",
        env={"TLC_MONTH": "{{ params.month }}"},
        append_env=True,
        do_xcom_push=False,
        execution_timeout=timedelta(minutes=30),
    )

    # Install dbt packages before building; a failure stops the task immediately.
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="""
            set -e
            /opt/taxi/.venv/bin/dbt deps --profiles-dir /opt/taxi/profiles
            /opt/taxi/.venv/bin/dbt build --profiles-dir /opt/taxi/profiles --select +fct_trips+
        """,
        cwd="/opt/taxi/nyc_taxi_analytics",
        do_xcom_push=False,
        execution_timeout=timedelta(minutes=30),
    )

    # dbt runs only after the monthly ingestion succeeds.
    ingest_month >> dbt_build
