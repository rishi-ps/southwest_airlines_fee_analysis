-- Splitting regional airlines' traffic across brands must not create or lose passengers.
with before_split as (
    select month_start, sum(passengers) as passengers
    from {{ ref('stg_t100_segments') }}
    group by 1
),
after_split as (
    select month_start, sum(passengers) as passengers
    from {{ ref('int_route_brand_month') }}
    group by 1
)
select b.month_start, b.passengers, a.passengers
from before_split b
join after_split a using (month_start)
where abs(b.passengers - a.passengers) > 0.5
