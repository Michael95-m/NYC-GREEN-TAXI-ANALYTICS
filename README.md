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
├── sql/
│   └── setup/
│       └── 01_snowflake_setup.sql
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
set -a
source ./.env
set +a

cd nyc_taxi_analytics
dbt debug --profiles-dir .
```

Look for `All checks passed!`. In a new terminal, activate the environment
and load `.env` again before running dbt.

To validate the dbt configuration without connecting to Snowflake, run
`dbt parse --profiles-dir .` from the dbt project folder. The first models
and source tables will be added in later milestones.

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
