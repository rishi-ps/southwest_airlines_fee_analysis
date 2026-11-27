-- Southwest vs. all rival brands on each city pair, by month.
-- Passenger share = seat share x (Southwest load factor / route load factor), so a change in
-- passenger share splits exactly into a capacity part (seat share: flights added or cut) and a
-- demand part (passenger share - seat share: how full Southwest's planes are relative to rivals').
with monthly as (
    select
        month_start,
        market_a,
        market_b,
        sum(case when brand = 'WN' then passengers else 0 end)  as wn_passengers,
        sum(case when brand != 'WN' then passengers else 0 end) as rival_passengers,
        sum(case when brand = 'WN' then seats else 0 end)       as wn_seats,
        sum(case when brand != 'WN' then seats else 0 end)      as rival_seats,
        sum(case when brand = 'WN' then departures else 0 end)  as wn_departures,
        sum(case when brand != 'WN' then departures else 0 end) as rival_departures
    from {{ ref('int_route_brand_month') }}
    group by 1, 2, 3
)

select
    r.route_id,
    m.month_start,
    extract(year from m.month_start)  as year,
    extract(month from m.month_start) as calendar_month,
    {{ months_between('m.month_start', "date '2025-06-01'") }} as months_since_bag_fees,
    case
        when m.month_start >= date '2026-02-01' then 'Bag fees + assigned seats'
        when m.month_start >= date '2025-06-01' then 'Bag fees'
        else 'Before'
    end as policy_period,
    r.route_type,
    m.wn_passengers,
    m.rival_passengers,
    m.wn_seats,
    m.rival_seats,
    m.wn_departures,
    m.rival_departures,
    {{ safe_div('m.wn_passengers', 'm.wn_passengers + m.rival_passengers') }} as wn_passenger_share,
    {{ safe_div('m.wn_seats', 'm.wn_seats + m.rival_seats') }}                as wn_seat_share,
    {{ safe_div('m.wn_passengers', 'm.wn_seats') }}                           as wn_load_factor,
    {{ safe_div('m.rival_passengers', 'm.rival_seats') }}                     as rival_load_factor
from monthly as m
inner join {{ ref('dim_routes') }} as r
    on r.market_a = m.market_a and r.market_b = m.market_b
