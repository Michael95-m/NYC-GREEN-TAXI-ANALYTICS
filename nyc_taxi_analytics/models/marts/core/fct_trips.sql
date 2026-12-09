{{ config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key='trip_key',
    on_schema_change='fail'
) }}

WITH TRIPS AS 
(
SELECT  
    *
FROM {{ ref('stg_tlc_green_taxi_trips') }} as staged
{% if is_incremental() %}
WHERE NOT EXISTS (
    SELECT 1
    FROM {{ this }} as existing
    WHERE existing.source_filename = staged.source_filename
      AND existing.source_file_row_number = staged.source_file_row_number
)
{% endif %}
),
zones AS
(
SELECT 
    *
FROM {{ ref('dim_zones')   }}
)
SELECT  
        t.vendor_id
    ,   case when t.vendor_id is null then 'Missing'
             else coalesce(v.vendor_name, 'Unmapped') end as vendor_name
    ,   t.pickup_datetime
    ,   t.dropoff_datetime
    ,   t.store_and_forward_flag
    ,   t.rate_code_id
    ,   case when t.rate_code_id is null then 'Missing'
             else coalesce(r.rate_code_name, 'Unmapped') end as rate_code_name
    ,   t.pickup_location_id
    ,   p.location_id as pickup_zone_id
    ,   coalesce(p.BOROUGH, '') as pickup_borough
    ,   coalesce(p.zone_name, '') as pickup_zone_name
    ,   coalesce(p.service_zone, '') as pickup_service_zone
    ,   t.dropoff_location_id
    ,   d.location_id as dropoff_zone_id
    ,   coalesce(d.BOROUGH, '') as dropoff_borough
    ,   coalesce(d.zone_name, '') as dropoff_zone_name
    ,   coalesce(d.service_zone, '') as dropoff_service_zone
    ,   t.passenger_count
    ,   t.trip_distance
    ,   t.fare_amount
    ,   t.extra_amount
    ,   t.mta_tax
    ,   t.tip_amount
    ,   t.tolls_amount
    ,   t.ehail_fee
    ,   t.improvement_surcharge
    ,   t.total_amount
    ,   t.payment_type
    ,   case when t.payment_type is null then 'Missing'
             else coalesce(pay.payment_type_name, 'Unmapped') end as payment_type_name
    ,   t.trip_type
    ,   case when t.trip_type is null then 'Missing'
             else coalesce(tt.trip_type_name, 'Unmapped') end as trip_type_name
    ,   t.congestion_surcharge
    ,   t.cbd_congestion_fee
    ,   t.request_source
    ,   t.source_filename
    ,   t.source_file_row_number
    ,   {{  dbt_utils.generate_surrogate_key([
            't.source_filename',
            't.source_file_row_number'
        ]) 
        }} as trip_key
FROM TRIPS t
LEFT JOIN zones p -- p means pickup
ON t.PICKUP_LOCATION_ID = p.LOCATION_ID
LEFT JOIN  zones d -- d means dropoff
ON t.DROPOFF_LOCATION_ID = d.LOCATION_ID
LEFT JOIN {{ ref('tlc_vendors') }} v
ON t.vendor_id = v.vendor_id
LEFT JOIN {{ ref('tlc_rate_codes') }} r
ON t.rate_code_id = r.rate_code_id
LEFT JOIN {{ ref('tlc_payment_types') }} pay
ON t.payment_type = pay.payment_type
LEFT JOIN {{ ref('tlc_trip_types') }} tt
ON t.trip_type = tt.trip_type
