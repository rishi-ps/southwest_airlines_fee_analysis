select
    carrier_code,
    carrier as carrier_name,
    cast(month as date)                                  as month_start,
    cast(domestic_departures as {{ float_type() }})      as departures,
    cast(domestic_passengers as {{ float_type() }})      as passengers,
    cast(domestic_seats as {{ float_type() }})           as seats
from {{ source('raw', 't100_carrier_month') }}
