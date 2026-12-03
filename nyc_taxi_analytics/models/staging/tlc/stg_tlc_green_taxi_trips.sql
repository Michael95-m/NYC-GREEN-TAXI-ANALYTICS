with source_trips as (
    select *
    from {{ source('tlc', 'green_trips') }}
),

standardized as (
    select
        vendorid as vendor_id,
        to_timestamp_ntz(lpep_pickup_datetime, 6) as pickup_datetime,
        to_timestamp_ntz(lpep_dropoff_datetime, 6) as dropoff_datetime,
        store_and_fwd_flag as store_and_forward_flag,
        ratecodeid as rate_code_id,
        pulocationid as pickup_location_id,
        dolocationid as dropoff_location_id,
        passenger_count,
        trip_distance,
        fare_amount,
        extra as extra_amount,
        mta_tax,
        tip_amount,
        tolls_amount,
        ehail_fee,
        improvement_surcharge,
        total_amount,
        payment_type,
        trip_type,
        congestion_surcharge,
        cbd_congestion_fee,
        request_source,
        source_filename,
        source_file_row_number
    from source_trips
)

select
    standardized.*,
    fare_amount < 0 as has_negative_fare,
    fare_amount = 0 as has_zero_fare,
    tolls_amount < 0 as has_negative_tolls,
    total_amount < 0 as has_negative_total,
    trip_distance < 0 as has_negative_distance,
    trip_distance = 0 as has_zero_distance
from standardized