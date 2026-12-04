with src_zones as (
    SELECT
        count(*) as src_zone_cnt
    FROM {{ source('tlc', 'taxi_zones') }}
),
stg_zones as (
    SELECT
        count(*) as stg_zone_cnt
    FROM {{ ref('stg_tlc_zones') }}
)
select
    src_zone_cnt, stg_zone_cnt
from src_zones, stg_zones
where src_zone_cnt <> stg_zone_cnt