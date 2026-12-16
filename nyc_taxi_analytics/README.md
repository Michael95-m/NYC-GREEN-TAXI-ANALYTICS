# dbt project

See the [repository README](../README.md) for setup and project milestones.

- `models/staging/tlc/`: source column names, types, and quality flags (views).
- `models/marts/core/`: trip fact table and zone dimension (tables).
- `models/marts/reporting/`: aggregates for dashboard queries (tables).

For version one, dbt models share `NYC_TAXI.DEV`. Original source tables live
in `NYC_TAXI.RAW`. Model folders do not create separate Snowflake schemas.

## Model overview

| Model | One row represents | Use it for |
| --- | --- | --- |
| `dim_zones` | One TLC location ID | Look up zone names, boroughs, and service zones. |
| `fct_trips` | One source green taxi trip record | Inspect trip times, charges, and pickup and drop-off locations. |
| `rpt_green_taxi_daily` | One pickup date | Track daily trips and monetary totals. |
| `rpt_green_taxi_pickup_activity` | One observed pickup date, hour, and location ID | Compare pickup activity, fares, and durations across zones and hours. |

## Dashboard lineage

The [dashboard exposure](models/exposures.yml) documents the Metabase dashboard
as a downstream consumer of both reporting models. dbt can follow these
dependencies back through the fact, dimensions, staging models, and sources.

From the repository root, inspect the dashboard's upstream models without
connecting to Snowflake:

```sh
uv run dbt ls --project-dir nyc_taxi_analytics --profiles-dir .github/dbt \
  --select +exposure:nyc_green_taxi_dashboard --resource-type model
```

To view the lineage graph locally, first run `dbt deps`, then parse and generate
docs with an empty warehouse catalog. These commands also run from the repo root:

```sh
uv run dbt deps --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
uv run dbt parse --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
uv run dbt docs generate --no-compile --empty-catalog \
  --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
uv run dbt docs serve --host 127.0.0.1 --port 8081 \
  --project-dir nyc_taxi_analytics --profiles-dir .github/dbt
```

Open the docs URL printed by dbt and select the exposure to view its lineage.
The empty catalog omits warehouse column metadata; model descriptions and
dependencies are still available. Choose another port if 8081 is in use.

The exposure documents dependencies; it does not create, refresh, or validate
the live Metabase dashboard. Its URL points to the existing local installation.
Update it when recreating the dashboard with a different host, port, or ID.

## Model conventions

State what one row represents in each model's YAML description. Name the source
record or business key that identifies the row. For an aggregate, list every
dimension in the grain and document which trip records qualify.

For each reporting model:

- Describe every output column. For each metric, give its unit, eligibility rule,
  and treatment of missing values. Both taxi reports sum signed, non-null monetary
  amounts in USD. A group with no reported values for a charge has a null sum.
- Test the grain with `unique` or `dbt_utils.unique_combination_of_columns`.
  Apply `not_null` only to required fields. A missing pickup location ID is a
  valid group in the pickup activity report.
- Reconcile counts and sums against the upstream fact at the reporting grain.
  Compare both directions so missing and extra groups appear in the results.
  Compare currency at cent precision.
- Store the numerator and eligible count for averages. When combining groups,
  sum each component first and divide using `nullif(sum(eligible_count), 0)`.
  Use a unit test when eligibility rules affect the denominator.

With the project environment loaded, run the reporting models and their tests
from this directory:

```bash
dbt build --profiles-dir . --select path:models/marts/reporting
```

## Incremental trip loading

`fct_trips` merges new source records using `trip_key`. Subsequent runs select
filename and row-number pairs absent from the existing fact. Older pickup dates
are eligible, so backfilled monthly files can be processed.

From this directory with the project environment loaded, run:

```sh
dbt build --profiles-dir . --select +fct_trips+
```

Treat loaded source files as immutable. Repeating a build with identical input
adds zero fact records. Source uniqueness tests must pass before ingestion is
considered complete.

For corrected files, follow the [single-file replacement procedure](../docs/ingestion.md#replace-one-corrected-monthly-file),
then rebuild the fact and downstream reports with
`dbt build --profiles-dir . --full-refresh --select +fct_trips+`. This also
refreshes historical zone labels after a lookup change.

### TLC code labels

Four [dbt seeds](seeds/) map provider, rate, payment, and trip type codes
using the [TLC Green Taxi data dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_green.pdf).
The fact keeps the original codes and adds readable names. `Missing` means
the source code was SQL `NULL`. `Unmapped` means a non-null code is absent
from the lookup. The documented unknown codes retain their TLC labels,
including rate code `99` and payment type `5`.

For an existing environment, run the full refresh command above once to load
the seeds and populate the four new label columns on historical rows. An
ordinary incremental build rejects the schema change so it cannot leave
historical labels unpopulated. After any later lookup label changes, use the
same full refresh command to update historical labels.
