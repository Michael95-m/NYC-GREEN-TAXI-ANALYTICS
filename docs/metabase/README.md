# Rebuild the NYC Green Taxi dashboard

## Start Metabase

Install Docker with Compose and start the Docker engine. Complete the [Snowflake and dbt setup](../../README.md) and build the two reporting tables in `NYC_TAXI.DEV`. Run this from the repository root:

```sh
docker compose -f compose.metabase.yaml up -d
docker compose -f compose.metabase.yaml logs -f metabase
```

When initialization finishes, press Ctrl+C to leave the logs. Open [local Metabase](http://localhost:3001) and create a local administrator account. If port 3001 is occupied, run `METABASE_PORT=3002 docker compose -f compose.metabase.yaml up -d` and open port 3002 instead.

## Connect Snowflake

In **Admin → Databases → Add a database**, choose **Snowflake**. Enter your account identifier, warehouse, database (`NYC_TAXI`), and Snowflake username. For key-pair authentication, supply the private key for that user in the connection form and its passphrase if encrypted. Use a role with warehouse, database, and schema usage and SELECT access to both reporting tables. Save and verify the connection. Keep credentials outside Git.

## Build the four cards

Create a dashboard named **NYC Green Taxi — September 2026**. For each card, select **New → SQL query**, select the Snowflake connection, paste the SQL, and click **Run**. Choose the visualization below, then save the question to the dashboard.

| Card | SQL | Visualization settings | September 2026 check |
| --- | --- | --- | --- |
| Daily trips | Use the query below | Line, pickup date on X and trip count on Y | September 5 has 1,243 trips |
| Top 10 pickup zones | [Zone ranking](../../sql/reporting/top_pickup_zones.sql) | Horizontal bar, pickup zone as category and trips as value, in descending trip order | East Harlem North (74) leads with 10,966 |
| Hourly pickups by zone | [Pickup hours](../../sql/reporting/pickup_hours_by_zone.sql) | Line, pickup hour on X, trips on Y, one series per pickup zone | East Harlem North (74) has 932 trips at hour 8 |
| Borough comparison | [Borough comparison](../../sql/reporting/borough_comparison.sql) | Table with pickup borough, trips, average fare, and average duration | Queens has 12,703 trips and a $28.26 average fare |

```sql
select pickup_date, trip_count
from NYC_TAXI.DEV.RPT_GREEN_TAXI_DAILY
where pickup_date >= date '2026-09-01'
  and pickup_date < date '2026-10-01'
order by pickup_date;
```

The checks use the original September-only load. A later backfill can change totals if another file contains September pickups. Compare your layout with the [dashboard screenshots](../../README.md#dashboard).

## Trace the dashboard's data dependencies

The [dbt exposure](../../nyc_taxi_analytics/models/exposures.yml) links this
dashboard to `rpt_green_taxi_daily` and `rpt_green_taxi_pickup_activity`.
Follow the [lineage instructions](../../nyc_taxi_analytics/README.md#dashboard-lineage)
to see their upstream dependencies. If you recreate the dashboard, update
the exposure URL to match its actual Metabase address and dashboard ID.

## Stop and resume

Use `docker compose -f compose.metabase.yaml down` to stop. The named volume stores the local Metabase application database, including saved questions, connection settings, and dashboard layout. Run `docker compose -f compose.metabase.yaml up -d` from the same checkout to resume. The embedded database is for local development. Removing the volume deletes this instance's saved setup.
