-- Route-level T-100 passengers (scheduled service) should match BTS's published carrier totals
-- within 1% for Southwest and the three largest rivals. Catches incomplete downloads.
with route_level as (
    select operating_carrier as carrier_code, month_start, sum(passengers) as passengers
    from {{ ref('stg_t100_segments') }}
    group by 1, 2
)
select s.carrier_code, s.month_start, s.passengers as published, r.passengers as route_level
from {{ ref('stg_t100_carrier_month') }} as s
left join route_level as r
    on r.carrier_code = s.carrier_code and r.month_start = s.month_start
where s.carrier_code in ('WN', 'AA', 'DL', 'UA')
  and s.month_start >= (select min(month_start) from route_level)
  and s.month_start <= (select max(month_start) from route_level)
  and (r.passengers is null or abs(r.passengers / s.passengers - 1) > 0.01)
