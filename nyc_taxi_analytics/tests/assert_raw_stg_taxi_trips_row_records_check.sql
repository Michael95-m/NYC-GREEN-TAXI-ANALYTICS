with src_taxi_trips as (
    SELECT
        count(*) as src_trips_cnt
    FROM {{ source('tlc', 'green_trips') }}
),
stg_taxi_trips as (
    SELECT
        count(*) as stg_trips_cnt
    FROM {{ ref('stg_tlc_green_taxi_trips') }}
)
select
    src_trips_cnt, stg_trips_cnt
from src_taxi_trips, stg_taxi_trips
where src_trips_cnt <> stg_trips_cnt