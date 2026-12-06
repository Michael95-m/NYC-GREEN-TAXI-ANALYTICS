-- August 2026 Green Taxi backfill
-- Download green_tripdata_2026-08.parquet from
-- https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-08.parquet
-- In Snowsight, upload it to the root of NYC_TAXI.RAW.TLC_STAGE.
-- This backfill uses the existing GREEN_TRIPS table and TLC_PARQUET format.

USE ROLE SYSADMIN;
USE WAREHOUSE DBT_TAXI_WH;

LIST @NYC_TAXI.RAW.TLC_STAGE/green_tripdata_2026-08.parquet;

COPY INTO NYC_TAXI.RAW.GREEN_TRIPS
  FROM @NYC_TAXI.RAW.TLC_STAGE
  FILES = ('green_tripdata_2026-08.parquet')
  FILE_FORMAT = (FORMAT_NAME = 'NYC_TAXI.RAW.TLC_PARQUET')
  MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
  INCLUDE_METADATA = (
    SOURCE_FILENAME = METADATA$FILENAME,
    SOURCE_FILE_ROW_NUMBER = METADATA$FILE_ROW_NUMBER
  )
  ON_ERROR = ABORT_STATEMENT;

-- In the terminal, from nyc_taxi_analytics/ with the environment loaded:
-- dbt build --profiles-dir . --select +fct_trips+
-- After the build, compare counts by source file to include older pickup dates.
SELECT 'raw' AS layer, source_filename, COUNT(*) AS row_count
FROM NYC_TAXI.RAW.GREEN_TRIPS GROUP BY source_filename
UNION ALL
SELECT 'staging', source_filename, COUNT(*)
FROM NYC_TAXI.DEV.STG_TLC_GREEN_TAXI_TRIPS GROUP BY source_filename
UNION ALL
SELECT 'fact', source_filename, COUNT(*)
FROM NYC_TAXI.DEV.FCT_TRIPS GROUP BY source_filename
ORDER BY source_filename, layer;
