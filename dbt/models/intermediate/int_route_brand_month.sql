-- T-100 passengers, seats and departures by city pair, brand and month.
-- Regional airlines' traffic is split across the brands they fly for (int_brand_mix):
-- first by the route's own split, then the airline's overall split that month, then the
-- carrier seed's default brand, and finally the operating airline itself.
with seg as (
    select
        month_start,
        operating_carrier,
        market_a,
        market_b,
        sum(departures_performed)                  as departures,
        sum(seats)                                 as seats,
        sum(passengers)                            as passengers,
        sum(distance_miles * departures_performed) as distance_x_departures
    from {{ ref('stg_t100_segments') }}
    group by 1, 2, 3, 4
),

route_mix as (
    select * from {{ ref('int_brand_mix') }} where level = 'route'
),

carrier_mix as (
    select * from {{ ref('int_brand_mix') }} where level = 'carrier'
),

allocated as (
    select
        seg.*,
        coalesce(rm.marketing_carrier, cm.marketing_carrier, c.default_brand, seg.operating_carrier) as brand,
        coalesce(rm.share, cm.share, 1.0) as brand_share,
        case
            when rm.share is not null then 'route'
            when cm.share is not null then 'carrier'
            when c.default_brand is not null then 'seed'
            else 'self'
        end as allocation_method
    from seg
    left join route_mix as rm
        on  rm.month_start = seg.month_start
        and rm.operating_carrier = seg.operating_carrier
        and rm.market_a = seg.market_a
        and rm.market_b = seg.market_b
    left join carrier_mix as cm
        on  rm.share is null
        and cm.month_start = seg.month_start
        and cm.operating_carrier = seg.operating_carrier
    left join {{ ref('carriers') }} as c
        on c.carrier_code = seg.operating_carrier
)

select
    month_start,
    market_a,
    market_b,
    brand,
    sum(departures * brand_share)            as departures,
    sum(seats * brand_share)                 as seats,
    sum(passengers * brand_share)            as passengers,
    {{ safe_div('sum(distance_x_departures * brand_share)', 'sum(departures * brand_share)') }} as avg_distance_miles,
    sum(case when operating_carrier != brand then passengers * brand_share else 0 end) as regional_passengers
from allocated
group by 1, 2, 3, 4
