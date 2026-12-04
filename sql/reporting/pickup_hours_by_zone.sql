with top_zones as (
    select pickup_location_id, max(pickup_zone_name) as zone_name, sum(trip_count) as trips
    from NYC_TAXI.DEV.RPT_GREEN_TAXI_PICKUP_ACTIVITY
    where pickup_date >= date '2026-09-01' and pickup_date < date '2026-10-01'
      and pickup_location_id is not null
    group by pickup_location_id
    order by trips desc, pickup_location_id
    limit 10
)
select a.pickup_hour as "Pickup hour",
       z.zone_name || ' (' || z.pickup_location_id || ')' as "Pickup zone",
       sum(a.trip_count) as "Trips"
from NYC_TAXI.DEV.RPT_GREEN_TAXI_PICKUP_ACTIVITY as a
join top_zones as z on a.pickup_location_id = z.pickup_location_id
where a.pickup_date >= date '2026-09-01' and a.pickup_date < date '2026-10-01'
group by 1, 2
order by 1, 2
