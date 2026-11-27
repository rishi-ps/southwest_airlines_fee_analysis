-- Which brand each operating airline flew for, by route and month, from the flight records.
-- Example: in June 2025 SkyWest (OO) flights between Denver and Boise were sold as United.
-- level = 'route' is the split on that city pair; level = 'carrier' is the airline's split
-- across all its routes that month, used when the route is missing from the flight data.
with by_route as (
    select
        month_start,
        operating_carrier,
        market_a,
        market_b,
        marketing_carrier,
        count(*) as flights
    from {{ ref('stg_flights') }}
    group by 1, 2, 3, 4, 5
),

by_carrier as (
    select
        month_start,
        operating_carrier,
        marketing_carrier,
        count(*) as flights
    from {{ ref('stg_flights') }}
    group by 1, 2, 3
)

select
    'route' as level,
    month_start, operating_carrier, market_a, market_b, marketing_carrier, flights,
    flights / sum(flights) over (partition by month_start, operating_carrier, market_a, market_b) as share
from by_route

union all

select
    'carrier' as level,
    month_start, operating_carrier,
    cast(null as {{ int_type() }}) as market_a,
    cast(null as {{ int_type() }}) as market_b,
    marketing_carrier, flights,
    flights / sum(flights) over (partition by month_start, operating_carrier) as share
from by_carrier
