-- Card share among trips recorded as either card or cash.
with borough_counts as (
    select
        coalesce(nullif(pickup_borough, ''), 'Missing borough') as pickup_borough,
        count(*) as total_trips,
        count(case when payment_type_name = 'Credit card' then 1 end) as card_trips,
        count(case when payment_type_name = 'Cash' then 1 end) as cash_trips,
        count(case when payment_type is null then 1 end) as missing_payment_trips
    from {{ ref('fct_trips') }}
    where pickup_datetime >= '2026-06-01'::date
      and pickup_datetime < '2026-10-01'::date
    group by 1
)
select
    pickup_borough,
    total_trips,
    card_trips,
    cash_trips,
    missing_payment_trips,
    total_trips - card_trips - cash_trips - missing_payment_trips as other_payment_trips,
    round(100.0 * card_trips / nullif(card_trips + cash_trips, 0), 2) as card_share_pct
from borough_counts
order by card_trips + cash_trips desc, pickup_borough;
