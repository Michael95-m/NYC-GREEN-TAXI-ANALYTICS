with stg_zones as (
    select 
        count(*) as stg_cnt
    from {{ ref('stg_tlc_zones') }}
),
dim_taxi_zones as (
    select 
        count(*) as dim_zone_cnt
    from {{ ref('dim_zones') }}
)
select 
    stg_zones.stg_cnt, dim_taxi_zones. dim_zone_cnt
from 
    stg_zones, dim_taxi_zones
where stg_zones.stg_cnt <> dim_taxi_zones. dim_zone_cnt