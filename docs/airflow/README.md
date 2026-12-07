# Run Airflow locally

This setup starts Airflow 3.3.1 with a PostgreSQL metadata database using
Docker Compose. It uses Airflow's `standalone` command for local practice.
PostgreSQL stores orchestration metadata; the taxi data stays in Snowflake.

The manually triggered `green_taxi_monthly` DAG runs `ingest_month` followed
by `dbt_build`. A validated `month` parameter selects the TLC source file.
There is no automatic schedule, and only one DAG run executes at a time.

Complete the [ingestion setup](../ingestion.md) first, including the grants
and root `.env`. The private key path must be an absolute path. Compose mounts
that file read-only at `/run/secrets/snowflake_key.p8` and passes the account
and passphrase at runtime. Credentials are excluded from the image build.
The local Docker runtime can access these credentials, so keep access to it local.

## 1. Start Airflow

Start Docker Desktop. From the repository root:

```sh
docker compose -f compose.airflow.yaml up -d --build
docker compose -f compose.airflow.yaml logs -f airflow
```

The first run downloads the images, installs locked project dependencies in
`/opt/taxi/.venv` separately from Airflow, and initializes the database. Wait for
Airflow to finish starting, then press Ctrl+C to leave the logs; the services
continue running. Check their state:

```sh
docker compose -f compose.airflow.yaml ps
```

Open [Airflow](http://localhost:8080). If port 8080 is occupied, use
`AIRFLOW_PORT=8081 docker compose -f compose.airflow.yaml up -d` and open
port 8081 instead.

## 2. Log in

The username is `admin`. Airflow generates its password on first startup.
Read it locally with:

```sh
docker compose -f compose.airflow.yaml exec airflow \
  cat /opt/airflow/simple_auth_manager_passwords.json.generated
```

Use the password associated with `admin`. Keep the generated password local.
Open **DAGs** and find `green_taxi_monthly`. Allow the DAG processor time to
discover it. If it does not appear, check for import errors:

```sh
docker compose -f compose.airflow.yaml exec airflow airflow dags list-import-errors
```

## 3. Trigger a repeat run

Enable `green_taxi_monthly`, then select **Trigger DAG**. Enter `2026-07`
in the month field for the first run, since July is already loaded.

The task order is:

```text
ingest_month -> dbt_build
```

`ingest_month` calls the existing Python loader. `dbt_build` runs `dbt deps`
and then `dbt build --select +fct_trips+`. A failed ingestion prevents dbt
from starting. Each task has one retry after a one-minute delay.

Check each task's logs. For the July repeat, expect zero raw rows loaded,
zero fact rows affected, and passing dbt tests. Airflow's download volume
starts empty, so its first run downloads July even if the file already exists
in your Mac's `data/` directory. It should reuse the staged file and raw load
history. Verify counts using the [ingestion guide](../ingestion.md#5-verify-counts-and-repeat-behavior).

The dbt project and loader are copied into the image. Rebuild with
`docker compose -f compose.airflow.yaml up -d --build` after changing them.
The DAG folder is mounted read-only from the repository, so DAG edits do not
need an image rebuild. Avoid running a local terminal dbt build at the same
time as an Airflow run against `NYC_TAXI.DEV`.

## 4. Stop and resume

```sh
docker compose -f compose.airflow.yaml down
docker compose -f compose.airflow.yaml up -d
```

Named volumes retain the Airflow metadata, generated credentials, logs, and downloaded files.
Removing these volumes deletes the local Airflow setup and run history.
This Compose project is separate from the root `compose.metabase.yaml` used by Metabase.

The PostgreSQL credentials in this file are local development defaults.
Its database port is not published, and the Airflow UI is bound to localhost.
This setup is intended for local practice.

## Download directory permissions

The image creates `/opt/taxi/data` owned by the Airflow user (UID 50000).
New download volumes inherit that ownership. If a volume was created before
this fix, repair its directory once without deleting its data:

```sh
docker compose -f compose.airflow.yaml exec --user 0 airflow \
  chown 50000:0 /opt/taxi/data
```

Tasks continue running as the regular Airflow user. Clear the failed
`ingest_month` task in the UI to retry it after repairing the directory.

Reference: [Airflow standalone quick start](https://airflow.apache.org/docs/apache-airflow/3.3.1/start.html).
