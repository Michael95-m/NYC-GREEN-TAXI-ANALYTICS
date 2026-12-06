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

For corrected files, replace the affected raw batch first, then rebuild the fact
and downstream reports with `dbt build --profiles-dir . --full-refresh --select +fct_trips+`.
This also refreshes historical zone labels after a lookup change.
