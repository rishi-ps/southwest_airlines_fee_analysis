-- One row per city pair, classified using the 12 months before bag fees (baseline).
-- route_type:
--   Overlap         Southwest and at least one rival brand each flew it every baseline month
--   Southwest only  Southwest flew it every baseline month and no rival flew it in any month
--   Partial         Southwest flew it in some baseline months, or rivals came and went
--   No Southwest    Southwest didn't fly it in the baseline
{% set min_deps = var('min_monthly_departures') %}
with base as (
    select *
    from {{ ref('int_route_brand_month') }}
    where month_start between date '{{ var("baseline_start") }}' and date '{{ var("baseline_end") }}'
),

brand_months as (
    select
        market_a,
        market_b,
        brand,
        sum(case when departures >= {{ min_deps }} then 1 else 0 end) as months_served,
        sum(passengers)  as passengers,
        sum(seats)       as seats
    from base
    group by 1, 2, 3
),

ranked_rivals as (
    select
        bm.*,
        c.carrier_type,
        row_number() over (partition by market_a, market_b order by passengers desc) as rival_rank
    from brand_months as bm
    left join {{ ref('carriers') }} as c on c.carrier_code = bm.brand
    where bm.brand != 'WN'
),

route_stats as (
    select
        market_a,
        market_b,
        max(case when brand = 'WN' then months_served else 0 end)   as wn_months_served,
        sum(case when brand = 'WN' then passengers else 0 end)       as baseline_wn_passengers,
        sum(case when brand != 'WN' then passengers else 0 end)      as baseline_rival_passengers,
        sum(case when brand = 'WN' then seats else 0 end)            as baseline_wn_seats,
        sum(case when brand != 'WN' then seats else 0 end)           as baseline_rival_seats
    from brand_months
    group by 1, 2
),

rival_stats as (
    select
        market_a,
        market_b,
        max(months_served)                                                     as rival_max_months_served,
        sum(case when months_served = 12 then 1 else 0 end)                    as n_full_rivals,
        max(case when months_served = 12 and carrier_type = 'Ultra-low-cost' then 1 else 0 end) as has_ulcc_rival,
        max(case when months_served = 12 and carrier_type = 'Legacy' then 1 else 0 end)         as has_legacy_rival,
        max(case when rival_rank = 1 then brand end)                           as main_rival,
        max(case when rival_rank = 1 then carrier_type end)                    as main_rival_type
    from ranked_rivals
    group by 1, 2
),

distance as (
    select market_a, market_b,
           {{ safe_div('sum(avg_distance_miles * departures)', 'sum(departures)') }} as distance_miles
    from {{ ref('int_route_brand_month') }}
    group by 1, 2
)

select
    concat(cast(r.market_a as {{ string_type() }}), '-', cast(r.market_b as {{ string_type() }})) as route_id,
    r.market_a,
    r.market_b,
    concat(ma.city_name, ' – ', mb.city_name)    as route_name,
    ma.city_name                                  as city_a,
    mb.city_name                                  as city_b,
    ma.airports                                   as airports_a,
    mb.airports                                   as airports_b,
    round(d.distance_miles)                       as distance_miles,
    (ma.is_leisure or mb.is_leisure)              as is_leisure,
    case
        when r.wn_months_served = 0 then 'No Southwest'
        when r.wn_months_served = 12 and coalesce(rv.rival_max_months_served, 0) = 12 then 'Overlap'
        when r.wn_months_served = 12 and coalesce(rv.rival_max_months_served, 0) = 0 then 'Southwest only'
        else 'Partial'
    end                                            as route_type,
    r.wn_months_served,
    coalesce(rv.n_full_rivals, 0)                  as n_full_rivals,
    coalesce(rv.has_ulcc_rival, 0) = 1             as has_ulcc_rival,
    coalesce(rv.has_legacy_rival, 0) = 1           as has_legacy_rival,
    rv.main_rival,
    rv.main_rival_type,
    r.baseline_wn_passengers,
    r.baseline_rival_passengers,
    {{ safe_div('r.baseline_wn_passengers', 'r.baseline_wn_passengers + r.baseline_rival_passengers') }} as baseline_wn_share,
    {{ safe_div('r.baseline_wn_passengers', 'r.baseline_wn_seats') }}         as baseline_wn_load_factor,
    {{ safe_div('r.baseline_rival_passengers', 'r.baseline_rival_seats') }}   as baseline_rival_load_factor
from route_stats as r
left join rival_stats as rv using (market_a, market_b)
left join distance as d using (market_a, market_b)
left join {{ ref('int_city_markets') }} as ma on ma.city_market_id = r.market_a
left join {{ ref('int_city_markets') }} as mb on mb.city_market_id = r.market_b
