-- Domestic traffic and reliability by brand and month.
with traffic as (
    select
        month_start,
        brand as carrier_code,
        sum(passengers) as passengers,
        sum(seats)      as seats,
        sum(departures) as departures
    from {{ ref('int_route_brand_month') }}
    group by 1, 2
),

ops as (
    select
        month_start,
        marketing_carrier as carrier_code,
        count(*)               as scheduled_flights,
        sum(is_cancelled)      as cancelled_flights,
        sum(case when is_cancelled = 0 and is_diverted = 0 then is_late_15 else 0 end) as late_flights,
        sum(case when is_cancelled = 0 and is_diverted = 0 then 1 else 0 end)          as completed_flights
    from {{ ref('stg_flights') }}
    group by 1, 2
),

totals as (
    select month_start, sum(passengers) as all_passengers
    from traffic
    group by 1
)

select
    coalesce(t.month_start, o.month_start)   as month_start,
    coalesce(t.carrier_code, o.carrier_code) as carrier_code,
    c.carrier_name,
    c.carrier_type,
    t.passengers,
    t.seats,
    t.departures,
    {{ safe_div('t.passengers', 't.seats') }}             as load_factor,
    {{ safe_div('t.passengers', 'tot.all_passengers') }}  as domestic_passenger_share,
    o.scheduled_flights,
    {{ safe_div('o.cancelled_flights', 'o.scheduled_flights') }}  as cancellation_rate,
    {{ safe_div('o.late_flights', 'o.completed_flights') }}       as late_arrival_rate
from traffic as t
full outer join ops as o
    on o.month_start = t.month_start and o.carrier_code = t.carrier_code
left join totals as tot
    on tot.month_start = coalesce(t.month_start, o.month_start)
left join {{ ref('carriers') }} as c
    on c.carrier_code = coalesce(t.carrier_code, o.carrier_code)
