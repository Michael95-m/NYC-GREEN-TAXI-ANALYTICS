# dbt project

See the [repository README](../README.md) for setup and project milestones.

- `models/staging/tlc/`: source column names, types, and quality flags (views).
- `models/marts/core/`: trip fact table and zone/date dimensions (tables).
- `models/marts/reporting/`: aggregates for dashboard queries (tables).

For version one, dbt models share `NYC_TAXI.DEV`. Original source tables live
in `NYC_TAXI.RAW`. Model folders do not create separate Snowflake schemas.
