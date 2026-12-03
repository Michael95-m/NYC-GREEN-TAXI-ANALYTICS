with TAXI_ZONES as (
    SELECT
        *
    FROM {{ source('tlc', 'taxi_zones') }}
)
select
    LOCATION_ID as location_id
,   BOROUGH  as borough
,   ZONE  as zone_name
,   SERVICE_ZONE  as service_zone
FROM TAXI_ZONES