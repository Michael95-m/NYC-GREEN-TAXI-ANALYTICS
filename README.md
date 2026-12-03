# NYC Green Taxi Analytics

A learning project using Snowflake, dbt Core, and Metabase to turn NYC Green
Taxi trip records into tested analytical models and a dashboard.

## Business questions

- How many trips were recorded each day?
- Which pickup zones and hours were busiest?
- How did average fare and trip duration differ by borough?

Recorded trips describe observed activity; they do not measure unmet demand.
Keep fare amount, tip amount, and total amount as separate measures.

## Initial scope and modeling

Start with September 2026 Green Taxi trips and the taxi zone lookup.
Use a transaction fact table with one row per source trip record, plus zone and
date dimensions. Join the zone dimension for both pickup and drop-off locations.
Preserve filename and source row number during loading to identify source records.

Data and field documentation: [NYC TLC](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

- [Green Taxi trips, September 2026 (Parquet)](https://d37ci6vzurychx.cloudfront.net/trip-data/green_tripdata_2026-09.parquet)
- [Taxi zones (CSV)](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)

## Project structure

```text
nyc-green-taxi-analytics/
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

Prerequisite: [uv](https://docs.astral.sh/uv/getting-started/installation/).
Run these from the repository root:

```sh
uv sync --locked
source .venv/bin/activate
dbt --version
```

uv uses the Python version in `.python-version` and manages the environment.
Core and the Snowflake adapter are currently pinned to 1.11.0.

Create your local configuration files, then open the copies in your editor.
Skip a copy command if that local file already exists:

```sh
cp .env.example .env
cp nyc_taxi_analytics/profiles.yml.example nyc_taxi_analytics/profiles.yml
```

The template expects the following Snowflake setup, provided by a later milestone:

| Object | Name |
| --- | --- |
| Service user | `DBT_NYC_TAXI` |
| Role | `DBT_NYC_TAXI_ROLE` |
| Warehouse | `DBT_TAXI_WH` |
| Database | `NYC_TAXI` |
| Source schema | `RAW` |
| dbt development schema | `DEV` |

Store the encrypted private key outside the repository, for example at
`~/.snowflake/keys/nyc_taxi_dbt.p8`. Edit the root `.env` file with your actual
account identifier, the absolute private-key path, and the key passphrase.
The variable names must match those in `profiles.yml.example`:

- `SNOWFLAKE_ACCOUNT`
- `SNOWFLAKE_PRIVATE_KEY_PATH`
- `DBT_ENV_SECRET_NYC_TAXI_KEY_PASSPHRASE`

Use shell-compatible assignments and single-quote values containing spaces or
shell special characters. The key path should be absolute, without `~`.
Keep `.env`, `profiles.yml`, and private keys out of Git; commit only templates
with placeholders.

Load the environment variables into the current zsh session from the repository root:

```sh
set -a
source .env
set +a
```

`set -a` automatically exports variables loaded from the file so dbt can read
them. `set +a` disables automatic export for subsequent assignments; the loaded
variables remain exported. Only source your own trusted configuration file.
Activating `.venv` does not load `.env`. Repeat activation and environment loading
when opening a new terminal. If already inside `nyc_taxi_analytics`, use
`source ../.venv/bin/activate` and `source ../.env` instead.

The account identifier is the value used by the Snowflake connector, without a
URL scheme or `.snowflakecomputing.com` suffix. The passphrase must match the key.

After provisioning Snowflake, enter the dbt project folder and test the connection:

```sh
cd nyc_taxi_analytics
dbt debug --profiles-dir .
```

To validate project configuration without testing a Snowflake connection, run
this from the same dbt project folder:

```sh
dbt parse --profiles-dir .
```

Parsing needs the profile and environment variables but does not validate the
Snowflake connection. There are no taxi models or sources yet. Add them before
running `dbt build`; raw loading and transformations come in later milestones.

## Milestones

1. `setup/project`: uv environment, dbt structure, profile template, and README.
2. `setup/snowflake`: user, role, warehouse, database, and schema setup SQL.
3. `feat/raw-data`: raw loading scripts and source inspection.
4. `feat/staging`: source definitions, staging models, and basic tests.
5. `feat/core-models`: fact/dimension models with tests and documentation.
6. `feat/data-quality`: additional business checks and documentation.
7. `feat/reporting`: reporting models and Metabase dashboard instructions.
8. `feat/incremental-loading`: additional months and incremental processing.

Merge each milestone into `main` before branching for the next one.
