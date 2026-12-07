# Monthly Green Taxi ingestion

Use [ingest_green_trips.py](../scripts/ingest_green_trips.py) to download one
TLC monthly Parquet file, upload it to Snowflake, and load `NYC_TAXI.RAW.GREEN_TRIPS`.
Run dbt afterwards to update the fact and reporting tables.

## 1. Complete the initial setup

Follow the root README's [local setup](../README.md#local-setup) and
[initial raw setup](../README.md#load-raw-data-into-snowflake) first. The monthly
command uses the existing service user, warehouse, stage, file format, and raw
table; it does not create them. The raw table must include `SOURCE_FILENAME`
and `SOURCE_FILE_ROW_NUMBER`.

The taxi zone lookup is shared across months. Keep the existing lookup for
this backfill; there is no need to download and load it again for each trip file.

### Grant the service role ingestion access

Run once in a Snowflake worksheet using a role authorized to grant these
privileges, such as the object owner. The initial setup already grants database,
schema, and warehouse usage and raw table read access.

```sql
GRANT READ ON STAGE NYC_TAXI.RAW.TLC_STAGE
  TO ROLE DBT_NYC_TAXI_ROLE;

GRANT WRITE ON STAGE NYC_TAXI.RAW.TLC_STAGE
  TO ROLE DBT_NYC_TAXI_ROLE;

GRANT INSERT ON TABLE NYC_TAXI.RAW.GREEN_TRIPS
  TO ROLE DBT_NYC_TAXI_ROLE;

GRANT USAGE ON FILE FORMAT NYC_TAXI.RAW.TLC_PARQUET
  TO ROLE DBT_NYC_TAXI_ROLE;
```

Grant `READ` before `WRITE` for the internal stage. The script uses the existing
`DBT_NYC_TAXI` service user with `DBT_NYC_TAXI_ROLE` and `DBT_TAXI_WH`.

## 2. Load the local environment

From the repository root:

```sh
uv sync --locked
source .venv/bin/activate
source scripts/load_env.sh
```

The helper exports the root `.env` values into the current terminal. Use
`source` so Python and dbt inherit them. Repeat this step in a new terminal.
Keep `.env` and the private key out of Git.

The script reads `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_PRIVATE_KEY_PATH`, and
`DBT_ENV_SECRET_NYC_TAXI_KEY_PASSPHRASE`. Connector 4.x receives the passphrase
through `private_key_file_pwd`.

## 3. Ingest a month

From the repository root, replace `2026-07` with the published file month:

```sh
uv run python scripts/ingest_green_trips.py 2026-07 --load
```

`--load` includes the upload. The script reuses a local file with Parquet
header and footer markers, or downloads it into the ignored `data/` folder.
This marker check is a basic format check, not a complete Parquet validation.
It then uploads to `NYC_TAXI.RAW.TLC_STAGE` and copies only the requested file
into `RAW.GREEN_TRIPS`, preserving source filename and file row number.
The load aborts on data errors.

To run only part of the workflow:

| Command suffix | Steps |
| --- | --- |
| `2026-07` | Download or reuse the local file |
| `2026-07 --upload` | Download and stage the file |
| `2026-07 --load` | Download, stage, and load the raw table |

For the verified July load, the script reported **41,252 rows loaded**.
An upload may report `SKIPPED` if the file is already staged.

## 4. Build the dbt models

In the same terminal:

```sh
cd nyc_taxi_analytics
dbt build --profiles-dir . --select +fct_trips+
```

This builds the upstream models, incrementally updates `fct_trips`, rebuilds
the downstream reports, and runs the selected tests. Return to the repository
root with `cd ..` before running the ingestion command for another month.

## 5. Verify counts and repeat behavior

Run in a Snowflake worksheet, changing the filename in all three places when
checking another month:

```sql
SELECT 'raw' AS layer, COUNT(*) AS row_count
FROM NYC_TAXI.RAW.GREEN_TRIPS
WHERE source_filename = 'green_tripdata_2026-07.parquet'
UNION ALL
SELECT 'staging', COUNT(*)
FROM NYC_TAXI.DEV.STG_TLC_GREEN_TAXI_TRIPS
WHERE source_filename = 'green_tripdata_2026-07.parquet'
UNION ALL
SELECT 'fact', COUNT(*)
FROM NYC_TAXI.DEV.FCT_TRIPS
WHERE source_filename = 'green_tripdata_2026-07.parquet';
```

For July, each layer contained **41,252 rows**. Check by source file because
some records can have pickup dates outside the file month.

Repeat the ingestion command and dbt build with the same inputs. The verified
July repeat reported `LOAD_SKIPPED`, `rows loaded: 0`, and
`File was loaded before.` The fact's `adapter_response.rows_affected` in
`nyc_taxi_analytics/target/run_results.json` was **0**, with **34 results and
0 failures**. File counts should remain unchanged after reruns.

## Current limits

Monthly files are treated as immutable. The command leaves existing staged
files in place and relies on Snowflake load history to skip previously loaded
files; that history is not a permanent deduplication ledger. See Snowflake's
[load metadata rules](https://docs.snowflake.com/en/user-guide/data-load-considerations-load#load-metadata).
Do not use
`FORCE = TRUE` for a routine rerun.

Replacing a historical file needs a deliberate reprocessing procedure because
the incremental fact selects unseen source record identities. See the
[incremental model guidance](../nyc_taxi_analytics/README.md).

The command can also run through the [local Airflow workflow](airflow/README.md).
[GitHub Actions](ci.md) validates pull requests without loading data or
connecting to Snowflake.

## June verification through Airflow

The first June 2026 run loaded **44,163 rows**. Snowflake queries confirmed
the same June-file count in raw, staging, and fact. Repeating the workflow
loaded **0 raw rows** and affected **0 fact rows**.

The repeat dbt build completed with 6 successful models, 27 passing tests,
and 1 warning test. The warning identifies 3 June-file records with drop-off
before pickup. Those source records remain in the fact, and their invalid
durations are excluded from the pickup activity report's duration measures.
The same warning on a rerun is expected. See the
[verification tracker](project-progress.md#june-2026-airflow-verification).
