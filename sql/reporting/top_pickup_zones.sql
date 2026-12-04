with top_zones as (
    select pickup_location_id, max(pickup_zone_name) as zone_name, sum(trip_count) as trips
    from NYC_TAXI.DEV.RPT_GREEN_TAXI_PICKUP_ACTIVITY
    where pickup_date >= date '2026-09-01' and pickup_date < date '2026-10-01'
      and pickup_location_id is not null
    group by pickup_location_id
    order by trips desc, pickup_location_id
    limit 10
)
select zone_name || ' (' || pickup_location_id || ')' as "Pickup zone", trips as "Trips"
from top_zones
order by trips desc, pickup_location_id
