# Monthly Green Taxi ingestion

Use [ingest_green_trips.py](../scripts/ingest_green_trips.py) to download one
TLC monthly Parquet file, upload it to Snowflake, and load `NYC_TAXI.RAW.GREEN_TRIPS`.
Run dbt afterwards to update the fact and reporting tables.

## 1. Complete the initial setup

Follow the root README's [local setup](../README.md#local-setup) and
[initial raw setup](raw-setup.md) first. The monthly
command uses the existing service user, warehouse, stage, file format, and raw
table. The raw table must include `SOURCE_FILENAME` and
`SOURCE_FILE_ROW_NUMBER`. Run [the ingestion ledger setup](../sql/raw/04_ingestion_log.sql)
once as the raw schema owner before running the monthly loader or Airflow DAG.
The setup creates the ledger and its writer lock and grants access to the
ingestion role.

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

`--load` includes the upload. The script reuses a local Parquet file or
downloads it into the ignored `data/` folder. Add `--refresh-download` to
download the current file from TLC and check for a revision. The loader
hashes a local snapshot and stages new candidates under a separate path.
The loader checks the required TLC columns and has Snowflake parse the
candidate into a fresh temporary table. After validating the row count and
row numbers, it publishes the raw rows and ledger record in one transaction.
The raw rows keep the original monthly filename and source row numbers.

To run only part of the workflow:

| Command suffix | Steps |
| --- | --- |
| `2026-07` | Download or reuse the local file |
| `2026-07 --upload` | Download and stage the file |
| `2026-07 --load` | Download, stage, and load the raw table |

For the verified July load, the script reported **41,252 rows loaded**.
The standalone `--upload` option can report `SKIPPED` if the file is already staged.

| Loader result | Meaning |
| --- | --- |
| `LOADED` | The file was absent from raw and the ledger. The loader publishes the validated rows and records their checksum, count, stage path, and registration time. |
| `ALREADY_LOADED` | The checksum and raw row count agree with the ledger. The loader adds zero rows. |
| `REGISTERED_EXISTING` | A batch predates the ledger and its row numbers and values match the candidate in both directions. The loader registers the checksum and adds zero rows. The registration time is when this check ran. |
| Revision or reconciliation error | The current candidate or raw batch differs from what was previously accepted. Investigate before reprocessing the file. |

The ledger and raw batch are checked again under a writer lock before
publishing. Use this command for CLI and Airflow loads so both paths respect
that lock. Coordinate any manual raw corrections with the ingestion workflow.
For a restatement of a registered file, update the accepted checksum and raw
batch together, then rebuild the fact and reports. The monthly loader handles
first loads, verified legacy registrations, and exact reruns.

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

Repeat the ingestion command and dbt build with the same inputs. With the
ledger in place, expect `ALREADY_LOADED` and `rows loaded: 0`. Before the
ledger was added, the verified July repeat reported `LOAD_SKIPPED`, `rows loaded: 0`, and
`File was loaded before.` The fact's `adapter_response.rows_affected` in
`nyc_taxi_analytics/target/run_results.json` was **0**, with **34 results and
0 failures**. File counts should remain unchanged after reruns.

## Current limits

Monthly file names identify logical batches. When TLC publishes a different
version under the same name, the loader stops for review. Use
`--refresh-download` to check the published copy. The ledger records the
accepted checksum and remains the record of what was loaded after
[Snowflake COPY metadata expires](https://docs.snowflake.com/en/user-guide/data-load-considerations-load#load-metadata).

The command can also run through the [local Airflow workflow](airflow/README.md).
[GitHub Actions](ci.md) validates pull requests without loading data or
connecting to Snowflake.

## Replace one corrected monthly file

Use this procedure when a corrected Parquet file supersedes a file already in
`RAW.GREEN_TRIPS`. An ordinary monthly rerun keeps the staged file and the fact
only inserts new source keys. A corrected file can change values, remove rows,
or move trips to different row positions.

1. **Identify and back up the batch.** Find the exact stored `source_filename`
   in `RAW.GREEN_TRIPS`, including any path prefix. Record its row count and
   save its rows in a backup table. Pause overlapping ingestion and dbt builds
   until validation is complete.
2. **Load and validate the revision separately.** Upload the corrected file
   to a separate stage path and load it into a fresh scratch table with the
   same columns as `RAW.GREEN_TRIPS`. Reuse the [loader's Parquet mapping](../scripts/ingest_green_trips.py),
   including `METADATA$FILE_ROW_NUMBER`. Compare the loaded count with the
   corrected file's count, check that row numbers are present and unique,
   and record the revision path and expected changes. Set the scratch rows'
   `source_filename` to the original stored batch name so both versions
   represent the same logical file in the warehouse.
3. **Replace only that batch in raw.** In one Snowflake session, open a
   transaction, delete rows filtered by that exact `source_filename`, and
   insert the validated scratch rows using an explicit column list. Before
   committing, verify the batch count and row-number uniqueness. Roll back
   if any statement or check fails. Create the scratch and backup tables
   before beginning the transaction. [Snowflake transactions](https://docs.snowflake.com/en/sql-reference/transactions)
4. **Rebuild and reconcile.** From the repo root with the environment loaded,
   run:

   ```sh
   uv run dbt build --project-dir nyc_taxi_analytics --profiles-dir nyc_taxi_analytics --full-refresh --select '+fct_trips+'
   ```

   Verify that the corrected file's counts match across raw, staging, and fact,
   and that the rest of the file counts stayed the same. Spot-check the
   corrected values in the fact and the affected reporting totals. A key-only
   check can pass even when a value at the same row position changed.
5. **Resume or recover.** Once the checks pass, resume normal runs. If the dbt
   rebuild fails after the raw change commits, resolve the failure and retry the
   full refresh. To undo the correction, replace that batch with the saved rows
   in a new transaction and rebuild again.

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
