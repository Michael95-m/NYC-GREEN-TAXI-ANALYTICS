with staging_keys as (
    select source_filename, source_file_row_number
    from {{ ref('stg_tlc_green_taxi_trips') }}
),

fact_keys as (
    select source_filename, source_file_row_number
    from {{ ref('fct_trips') }}
),

missing_from_fact as (
    select * from staging_keys
    except
    select * from fact_keys
),

unexpected_in_fact as (
    select * from fact_keys
    except
    select * from staging_keys
)

select 'missing_from_fact' as issue, source_filename, source_file_row_number
from missing_from_fact

union all

select 'unexpected_in_fact' as issue, source_filename, source_file_row_number
from unexpected_in_fact