select
    cast(pickup_datetime as date) as pickup_date,
    count(*) as trip_count,
    sum(fare_amount) as total_fare_amount,
    sum(tip_amount) as total_tip_amount,
    sum(extra_amount) as total_extra_amount,
    sum(mta_tax) as total_mta_tax,
    sum(tolls_amount) as total_tolls_amount,
    sum(total_amount) as total_reported_amount
from {{ ref('fct_trips') }}
where pickup_datetime is not null
group by 1
