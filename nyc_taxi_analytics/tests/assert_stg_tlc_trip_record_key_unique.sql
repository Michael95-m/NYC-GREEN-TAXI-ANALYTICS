select
    source_filename,
    source_file_row_number,
    count(*) as row_count
from {{ ref('stg_tlc_green_taxi_trips') }}
group by source_filename, source_file_row_number
having count(*) > 1