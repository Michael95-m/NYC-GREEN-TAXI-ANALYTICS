select pickup_borough as "Pickup borough",
       sum(trip_count) as "Trips",
       round(sum(total_fare_amount) / nullif(sum(fare_count), 0), 2) as "Average fare (USD)",
       round(sum(total_duration_seconds) / nullif(sum(duration_count), 0) / 60, 2) as "Average duration (min)"
from NYC_TAXI.DEV.RPT_GREEN_TAXI_PICKUP_ACTIVITY
    where pickup_date >= date '2026-09-01' and pickup_date < date '2026-10-01'
group by pickup_borough
order by "Trips" desc, "Pickup borough"
