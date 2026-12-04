select
    f.trip_key,
    t.pickup_location_id,
    f.pickup_zone_id,
    p.location_id as expected_pickup_zone_id,
    t.dropoff_location_id,
    f.dropoff_zone_id,
    d.location_id as expected_dropoff_zone_id
from {{ ref('fct_trips') }} as f
join {{ ref('stg_tlc_green_taxi_trips') }} as t
    on f.source_filename = t.source_filename
    and f.source_file_row_number = t.source_file_row_number
left join {{ ref('dim_zones') }} as p
    on t.pickup_location_id = p.location_id
left join {{ ref('dim_zones') }} as d
    on t.dropoff_location_id = d.location_id
where f.pickup_zone_id is distinct from p.location_id
   or f.dropoff_zone_id is distinct from d.location_id