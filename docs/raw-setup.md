# Initial raw data setup

Complete the root README's [local setup](../README.md#local-setup) first.
Run these manual steps once for a new Snowflake environment. They infer the
raw trip schema from the September file and load the initial taxi zone lookup.
Subsequent monthly trip loads use the
[Python ingestion command](ingestion.md) or [Airflow workflow](airflow/README.md).

## 1. Download the files to the folder `data`

From the repository root, run:

```sh
mkdir -p data

curl -fL 'https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-09.parquet' \
  -o data/green_tripdata_2026-09.parquet

curl -fL 'https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv' \
  -o data/taxi_zone_lookup.csv

ls -lh data/
```

## 2. Create a stage and upload the files

Open [the raw load script](../sql/raw/02_load_raw_data.sql) in a Snowflake worksheet
and run block A to set the worksheet context and create `TLC_STAGE`.

In Snowsight, select **Ingestion → Add Data → Load files into a Stage**.
Choose `NYC_TAXI.RAW.TLC_STAGE` and upload both files from the local `data/`
folder into the root of the stage. Run block B to list and preview the files.

## 3. Create and load the raw tables

Run block C to set up the target tables. Run the `CREATE TABLE GREEN_TRIPS`
statement only when the table is absent. It uses `INFER_SCHEMA` to read the
columns and types from the Parquet file.

Run block D to load the trip records and zone lookup. The Green Taxi load
captures the source filename and row number. The zone load reads the four
CSV columns in file order and skips the header.

## 4. Verify the raw load

Run block E and compare the counts with the first `COPY INTO` results. The
zone row count should match the distinct zone ID count. To check for duplicate
loads, rerun block D with the same files and confirm the counts stay the same.

To confirm `DBT_NYC_TAXI_ROLE` can read both tables, activate the local
environment and run `source scripts/load_env.sh` from the repository root.
Run the following command from inside
`nyc_taxi_analytics/` using the local dbt profile:

```sh
dbt show --profiles-dir . --limit 2 --inline "
  SELECT 'GREEN_TRIPS' AS TABLE_NAME, COUNT(*) AS LOADED_ROWS
  FROM NYC_TAXI.RAW.GREEN_TRIPS
  UNION ALL
  SELECT 'TAXI_ZONES', COUNT(*)
  FROM NYC_TAXI.RAW.TAXI_ZONES
"
```
