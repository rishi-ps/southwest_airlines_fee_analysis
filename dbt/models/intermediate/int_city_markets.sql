-- City market names: the busiest airport city in each market (e.g. 30194 -> "Dallas/Fort Worth, TX").
with by_city as (
    select origin_city_market_id as city_market_id, origin_city_name as city_name, origin as airport, passengers
    from {{ ref('stg_t100_segments') }}
),

names as (
    select city_market_id, city_name, sum(passengers) as passengers
    from by_city
    group by 1, 2
),

airports as (
    select city_market_id, airport, sum(passengers) as passengers
    from by_city
    group by 1, 2
),

ranked as (
    select *, row_number() over (partition by city_market_id order by passengers desc, city_name) as rn
    from names
)

select
    r.city_market_id,
    r.city_name,
    a.airports,
    l.city_market_id is not null as is_leisure
from ranked as r
left join (
    select city_market_id,
           string_agg(airport, ', ' order by passengers desc) as airports
    from airports
    where passengers > 0
    group by 1
) as a on a.city_market_id = r.city_market_id
left join {{ ref('leisure_markets') }} as l on l.city_market_id = r.city_market_id
where r.rn = 1
