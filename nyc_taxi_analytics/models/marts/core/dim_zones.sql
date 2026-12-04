with zones as 
(
    SELECT 
    *
    FROM {{ ref('stg_tlc_zones') }}
)
SELECT 
    *
FROM zones