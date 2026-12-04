with activity as (
    select pickup_date, sum(trip_count) as trip_count
    from {{ ref('rpt_green_taxi_pickup_activity') }}
    group by pickup_date
),
daily as (
    select pickup_date, trip_count
    from {{ ref('rpt_green_taxi_daily') }}
)

select
    coalesce(activity.pickup_date, daily.pickup_date) as pickup_date,
    activity.trip_count as activity_trips,
    daily.trip_count as daily_trips
from activity
full outer join daily on activity.pickup_date = daily.pickup_date
where activity.trip_count is distinct from daily.trip_count
