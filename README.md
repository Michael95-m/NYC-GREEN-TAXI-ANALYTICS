# NYC Green Taxi Analytics

An end-to-end analytics engineering pipeline using Airflow, Snowflake,
dbt Core, and Metabase to turn NYC Green Taxi trip records into tested
analytical models and a dashboard. It supports monthly ingestion, historical
backfills, incremental transformations, and data quality tests.

## Business questions

- How many trips were recorded each day?
- Which pickup zones and hours were busiest?
- How did average fare and trip duration differ by borough?

Recorded trips describe observed activity; they do not measure unmet demand.
Keep fare amount, tip amount, and total amount as separate measures.

## Data scope and modeling

Verified loads cover June through September 2026 Green Taxi files and the
taxi zone lookup. The dashboard screenshots show September pickup activity.
The trip fact contains one row per source trip record; the zone dimension
contains one row per location ID and enriches both pickup and drop-off locations.
Filename and file row number identify source records. Monthly files are treated
as immutable; corrected files require deliberate reprocessing. The
[dbt model overview](nyc_taxi_analytics/README.md#model-overview) lists the grain
and purpose of each model.

Data and field documentation: [NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

- [Green Taxi trips, September 2026 (Parquet)](https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-09.parquet)
- [Taxi zones (CSV)](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)

## Architecture

```mermaid
flowchart LR
    TLC["NYC TLC monthly Parquet"] --> Python["Python ingestion"]
    Zones["TLC zone lookup CSV"] --> Setup["Initial manual load"]
    subgraph Snowflake["Snowflake · NYC_TAXI"]
        Stage["RAW.TLC_STAGE"] --> Raw["RAW tables: trips and zones"]
        Raw --> Staging["DEV staging views"]
        Staging --> Core["DEV trip fact and zone dimension"]
        Core --> Reports["DEV reporting tables"]
    end
    Python --> Stage
    Setup --> Stage
    Reports --> Metabase["Metabase dashboard"]
    Airflow["Local Airflow · manual month input"] -. runs .-> Python
    Airflow -. runs .-> dbt["dbt Core"]
    dbt -. builds and tests .-> Staging
    dbt -. builds and tests .-> Core
    dbt -. builds and tests .-> Reports
```

Airflow coordinates the loader and dbt build. dbt executes transformations
inside Snowflake. The current environment uses `RAW` and `DEV` schemas.
GitHub Actions validates pull requests without Snowflake credentials.

## How this project was built

1. **Set up the project and warehouse.** Install the locked Python dependencies, configure dbt, and create the Snowflake schemas and service role. [Local setup](#local-setup)
2. **Load the first source data.** Load the September trip file and the taxi zone lookup, then inspect the raw tables. [Initial raw setup](docs/raw-setup.md)
3. **Build and test the dbt models.** Standardize the source columns in staging, build the trip fact and zone dimension, then test keys, zone joins, and row reconciliation. [Model overview](nyc_taxi_analytics/README.md#model-overview) · [Data quality](#data-quality)
4. **Build the reporting tables and dashboard.** Aggregate trips by day and by pickup date, hour, and location. Use the two reports in Metabase. [Dashboard](#dashboard)
5. **Add incremental loading and prove it can be rerun.** Backfill August, repeat the load, and compare the incremental result with a full rebuild. [Backfill verification](#incremental-backfill-verification)
6. **Automate repeatable work.** Add the monthly Python loader, run it with the dbt build in local Airflow, and validate pull requests with GitHub Actions. [Monthly ingestion](#monthly-ingestion) · [Pull request checks](#pull-request-checks)

The [project tracker](docs/project-progress.md) records the original milestones,
verification results, and planned improvements. To reproduce the current pipeline
on a fresh checkout, start with [Run the pipeline](#run-the-pipeline).

## Run the pipeline

Complete [local setup](#local-setup), the [initial raw setup](docs/raw-setup.md),
and the [ingestion grants](docs/ingestion.md#grant-the-service-role-ingestion-access)
first. Then choose a published month and use either execution method:

| Method | How to run |
| --- | --- |
| Terminal | From the repo root, run the commands below |
| Airflow | Follow the [Airflow guide](docs/airflow/README.md), trigger `green_taxi_monthly`, and enter the month |

```sh
source scripts/load_env.sh
uv run python scripts/ingest_green_trips.py 2026-06 --load
uv run dbt deps --project-dir nyc_taxi_analytics --profiles-dir nyc_taxi_analytics
uv run dbt build --project-dir nyc_taxi_analytics --profiles-dir nyc_taxi_analytics --select +fct_trips+
```

The loader downloads the file, uploads it to the stage, and loads the raw
trip table. dbt builds the incremental fact, rebuilds the reports, and runs
tests. See the [ingestion guide](docs/ingestion.md) for validation and repeat-run
behavior, and the [Metabase guide](docs/metabase/README.md) to view the results.

## Dashboard

[Rebuild this dashboard in Metabase](docs/metabase/README.md)

The [dbt dashboard exposure](nyc_taxi_analytics/models/exposures.yml) records
its reporting-model dependencies. See [dashboard lineage](nyc_taxi_analytics/README.md#dashboard-lineage)
to explore the graph locally.

The daily trips chart uses `rpt_green_taxi_daily`. The zone ranking, hourly pickup chart, and borough comparison use `rpt_green_taxi_pickup_activity`.

### Daily trips

![Daily green taxi pickups in September 2026](docs/images/green-taxi-daily-trips.png)

Daily pickups rose from 1,243 on September 5 to 1,778 on September 8. [Daily reconciliation test](nyc_taxi_analytics/tests/assert_rpt_green_taxi_daily_matches_fact.sql)

### Top 10 pickup zones

![Ten pickup zones ranked by trip count](docs/images/top-pickup-zones.png)

East Harlem North (74) led September with **10,966 pickups**. [Zone ranking query](sql/reporting/top_pickup_zones.sql)

### Hourly pickups by zone

![Hourly pickup totals for the ten busiest zones, with East Harlem North peaking at hour 8](docs/images/hourly-pickups-by-zone.png)

The upper green line is East Harlem North (74). Its peak of **932 pickups** combines all September trips starting there between 8:00 and 8:59 AM. [Hourly pickup query](sql/reporting/pickup_hours_by_zone.sql)

### Trips, fare, and duration by pickup borough

![Trip counts, average fares in USD, and average durations in minutes by pickup borough](docs/images/borough-comparison.png)

Average fare was **$28.26** for trips starting in Queens and **$16.39** for trips starting in Manhattan. [Borough comparison query](sql/reporting/borough_comparison.sql)

The [pickup activity mart](nyc_taxi_analytics/models/marts/reporting/rpt_green_taxi_pickup_activity.sql)
has one row per observed pickup date, pickup hour, and original pickup location ID.
Trips with missing lookup attributes remain in the mart. Rank known location IDs
by trip count and use their names and IDs together as chart labels.

Average fare includes signed, non-null fares, including zero. Average duration
includes trips whose drop-off is at or after pickup, including zero-length
trips. Missing timestamps and drop-offs before pickup are excluded from the
duration calculation. There is no upper duration cutoff, so unusually long
trips can increase the mean for a zone or borough if they fall within the
selected pickup dates. Both averages divide the summed measure by its own
eligible trip count after grouping. An empty denominator produces a null average.

## Incremental backfill verification

August 2026 added **40,687** source records. September remained at **46,676**
records. Raw, staging, and fact counts matched for each file after the load
and repeat run. Repeating the August `COPY INTO` loaded zero rows, and
repeating dbt affected zero fact rows.

A full rebuild in a separate schema matched the incremental fact in both
directions. Both reporting tables matched at USD cent precision. The August
file contributed no September pickups, so the September dashboard totals
stayed the same. Twelve August-file trips had September drop-offs. Two
recorded durations of 1,388 and 2,321 minutes warrant data-quality review.

See the [backfill script](sql/raw/03_backfill_green_trips_2026_08.sql) and
[verification tracker](docs/project-progress.md).

## Monthly ingestion

The Python command downloads a requested month, uploads it to the Snowflake
stage, and loads the raw trip table. The July 2026 file added **41,252 rows**,
with matching raw, staging, and fact counts. Repeat ingestion loaded zero
additional rows, and the repeat dbt build affected zero fact rows.

Follow the [monthly ingestion guide](docs/ingestion.md) for setup grants,
commands, dbt builds, and verification.

The [local Airflow guide](docs/airflow/README.md) runs the ingestion command
and dbt build as a manually triggered workflow, separately from Metabase.

Airflow also loaded the June 2026 file: **44,163 rows** matched across raw,
staging, and fact. Its repeat run loaded zero additional raw rows and affected
zero fact rows. Three June records have drop-off before pickup; they remain
visible as a warning and are excluded from the pickup report's duration
measures. See the [June verification](docs/project-progress.md#june-2026-airflow-verification).

## Pull request checks

GitHub Actions validates locked dependencies, Python and shell syntax, Compose
configuration, and dbt parsing. It uses a placeholder profile and requires no
Snowflake credentials. See the [CI guide](docs/ci.md) for what each check catches
and how to run it locally. Data tests continue to run in the Airflow dbt build.

## Project structure

```text
nyc-green-taxi-analytics/
├── .github/workflows/ci.yml
├── airflow/
│   ├── Dockerfile
│   └── dags/green_taxi_monthly.py
├── compose.airflow.yaml
├── compose.metabase.yaml
├── docs/
│   ├── raw-setup.md
│   ├── ingestion.md
│   ├── ci.md
│   ├── project-progress.md
│   ├── airflow/README.md
│   └── metabase/README.md
├── scripts/
│   ├── ingest_green_trips.py
│   └── load_env.sh
├── sql/
│   ├── setup/
│   │   └── 01_snowflake_setup.sql
│   └── raw/
│       └── 02_load_raw_data.sql
├── pyproject.toml
├── uv.lock
└── nyc_taxi_analytics/
    ├── dbt_project.yml
    ├── profiles.yml.example
    ├── models/
    │   ├── staging/tlc/
    │   └── marts/
    │       ├── core/
    │       └── reporting/
    └── tests/
```

The generated `.venv/`, local `profiles.yml`, logs, build artifacts, and `data/`
are ignored by Git. Keep `uv.lock` and `.python-version` in version control.

## Local setup

### 1. Create the Snowflake objects

In a Snowflake worksheet, run [the setup script](sql/setup/01_snowflake_setup.sql)
using a user who can switch to both `SYSADMIN` and `SECURITYADMIN`. The script
creates the objects below and grants the dbt role access.

| Object | Name |
| --- | --- |
| Service user | `DBT_NYC_TAXI` |
| Role | `DBT_NYC_TAXI_ROLE` |
| Warehouse | `DBT_TAXI_WH` |
| Database | `NYC_TAXI` |
| Source schema | `RAW` |
| dbt development schema | `DEV` |

### 2. Register the public key

Generate an encrypted key pair if you need one. In a Snowflake worksheet,
replace the placeholder with your public key body on one line, omitting the
PEM header and footer. Run this block:

```sql
USE ROLE SECURITYADMIN;

ALTER USER DBT_NYC_TAXI
  SET RSA_PUBLIC_KEY = '<YOUR_PUBLIC_KEY_BODY>';
```

Keep the matching encrypted private key outside the repository, for example
at `~/.snowflake/keys/nyc_taxi_dbt.p8`.

### 3. Set up dbt locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed.
In Terminal, from the repository root, install the locked dependencies and
activate the environment:

```sh
uv sync --locked
source .venv/bin/activate
dbt --version
```

Create the local configuration files. Skip either copy if its destination
already exists:

```sh
cp .env.example .env
cp nyc_taxi_analytics/profiles.yml.example nyc_taxi_analytics/profiles.yml
```

Edit the root `.env` file:

| Variable | Value |
| --- | --- |
| `SNOWFLAKE_ACCOUNT` | Snowflake account identifier, with the URL scheme and `.snowflakecomputing.com` suffix omitted |
| `SNOWFLAKE_PRIVATE_KEY_PATH` | Absolute path to the encrypted private key file |
| `DBT_ENV_SECRET_NYC_TAXI_KEY_PASSPHRASE` | Passphrase for that private key |

Use shell-compatible assignments and quote values containing spaces or shell
special characters. Keep your local `.env`, `profiles.yml`, and keys out of Git.

### 4. Check the connection

In the same terminal, start from the repository root. Load `.env`, move into
the dbt project folder, and run the connection check:

```sh
source scripts/load_env.sh

cd nyc_taxi_analytics
dbt debug --profiles-dir .
```

Look for `All checks passed!`. In a new terminal, activate the environment
and load `.env` again before running dbt.

To validate the dbt configuration without connecting to Snowflake, run
`dbt parse --profiles-dir .` from the dbt project folder. The dbt source definitions
and models are included in this repository.

## Initial raw setup

Create the stage, file formats, raw tables, and initial zone lookup using the
[initial raw setup guide](docs/raw-setup.md). These steps prepare a new Snowflake
environment. For subsequent monthly trip files, use the Python command or
Airflow workflow in [Run the pipeline](#run-the-pipeline).

## Data quality

- Incorrect pickup or drop-off zone matches fail the build.
- Trips with a drop-off before pickup raise a warning and stay in the fact table.
- The September 2026 batch contained 46,676 trips with zero missing or
  unmatched location IDs and zero drop-offs before pickup.
