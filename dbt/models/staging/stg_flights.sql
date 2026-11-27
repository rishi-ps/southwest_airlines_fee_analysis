-- One row per scheduled domestic flight, labeled with the brand it was sold under.
select
    flight_date,
    {{ dbt.date_trunc('month', 'flight_date') }} as month_start,
    marketing_carrier,
    operating_carrier,
    origin,
    dest,
    least(origin_city_market_id, dest_city_market_id)    as market_a,
    greatest(origin_city_market_id, dest_city_market_id) as market_b,
    cast(cancelled as {{ int_type() }})  as is_cancelled,
    cast(diverted as {{ int_type() }})   as is_diverted,
    cast(arr_del15 as {{ int_type() }})  as is_late_15
from {{ source('raw', 'flights') }}
where origin_city_market_id != dest_city_market_id
