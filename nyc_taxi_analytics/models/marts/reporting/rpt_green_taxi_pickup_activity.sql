with trips as (
    select
        pickup_datetime::date as pickup_date,
        hour(pickup_datetime) as pickup_hour,
        pickup_location_id,
        coalesce(nullif(pickup_zone_name, ''), 'Unknown zone') as pickup_zone_name,
        coalesce(nullif(pickup_borough, ''), 'Unknown borough') as pickup_borough,
        fare_amount,
        case when dropoff_datetime >= pickup_datetime
            then datediff(microsecond, pickup_datetime, dropoff_datetime) / 1000000.0
        end as duration_seconds
    from {{ ref('fct_trips') }}
    where pickup_datetime is not null
)

select
    pickup_date,
    pickup_hour,
    pickup_location_id,
    pickup_zone_name,
    pickup_borough,
    count(*) as trip_count,
    sum(fare_amount) as total_fare_amount,
    count(fare_amount) as fare_count,
    sum(duration_seconds) as total_duration_seconds,
    count(duration_seconds) as duration_count
from trips
group by pickup_date, pickup_hour, pickup_location_id, pickup_zone_name, pickup_borough
