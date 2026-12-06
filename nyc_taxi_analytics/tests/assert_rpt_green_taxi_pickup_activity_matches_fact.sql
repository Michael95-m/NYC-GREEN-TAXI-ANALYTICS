with expected as (
    select
        cast(pickup_datetime as date) as pickup_date,
        hour(pickup_datetime) as pickup_hour,
        pickup_location_id,
        count(*) as trip_count,
        round(sum(fare_amount), 2) as total_fare_amount,
        count(fare_amount) as fare_count,
        sum(case when dropoff_datetime >= pickup_datetime
            then datediff(microsecond, pickup_datetime, dropoff_datetime)
        end) / 1000000.0 as total_duration_seconds,
        count(case when dropoff_datetime >= pickup_datetime then 1 end) as duration_count
    from {{ ref('fct_trips') }}
    where pickup_datetime is not null
    group by pickup_date, pickup_hour, pickup_location_id
),

actual as (
    select
        pickup_date,
        pickup_hour,
        pickup_location_id,
        trip_count,
        round(total_fare_amount, 2) as total_fare_amount,
        fare_count,
        total_duration_seconds,
        duration_count
    from {{ ref('rpt_green_taxi_pickup_activity') }}
),

missing_or_different as (
    select * from expected
    except
    select * from actual
),

unexpected_or_different as (
    select * from actual
    except
    select * from expected
)

select 'fact' as result_side, * from missing_or_different
union all
select 'report' as result_side, * from unexpected_or_different
