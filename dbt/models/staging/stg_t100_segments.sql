-- Scheduled passenger service only (class F), passenger aircraft (config 1), domestic city pairs.
-- City-market IDs group nearby airports (e.g. Dallas Love Field and DFW), so a "route" is a
-- city pair in either direction: that is how travelers choose between airlines.
select
    {{ month_start('year', 'month') }}                     as month_start,
    unique_carrier                                         as operating_carrier,
    origin,
    dest,
    origin_city_market_id,
    dest_city_market_id,
    origin_city_name,
    dest_city_name,
    least(origin_city_market_id, dest_city_market_id)      as market_a,
    greatest(origin_city_market_id, dest_city_market_id)   as market_b,
    cast(departures_scheduled as {{ float_type() }})       as departures_scheduled,
    cast(departures_performed as {{ float_type() }})       as departures_performed,
    cast(seats as {{ float_type() }})                      as seats,
    cast(passengers as {{ float_type() }})                 as passengers,
    cast(distance as {{ float_type() }})                   as distance_miles
from {{ source('raw', 't100_segments') }}
where class = 'F'
  and aircraft_config = 1
  and origin_city_market_id != dest_city_market_id
  and departures_performed > 0
