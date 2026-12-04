with expected as (
    select
        cast(pickup_datetime as date) as pickup_date,
        count(*) as trip_count,
        round(sum(fare_amount), 2) as total_fare_amount,
        round(sum(tip_amount), 2) as total_tip_amount,
        round(sum(extra_amount), 2) as total_extra_amount,
        round(sum(mta_tax), 2) as total_mta_tax,
        round(sum(tolls_amount), 2) as total_tolls_amount,
        round(sum(total_amount), 2) as total_reported_amount
    from {{ ref('fct_trips') }}
    where pickup_datetime is not null
    group by 1
),

actual as (
    select
        pickup_date,
        trip_count,
        round(total_fare_amount, 2),
        round(total_tip_amount, 2),
        round(total_extra_amount, 2),
        round(total_mta_tax, 2),
        round(total_tolls_amount, 2),
        round(total_reported_amount, 2)
    from {{ ref('rpt_green_taxi_daily') }}
),

expected_only as (
    select * from expected
    except
    select * from actual
),

actual_only as (
    select * from actual
    except
    select * from expected
)

select 'expected' as result_side, * from expected_only
union all
select 'actual' as result_side, * from actual_only