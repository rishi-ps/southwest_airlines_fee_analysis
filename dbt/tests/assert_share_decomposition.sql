-- Passenger share must equal seat share x (Southwest load factor / route load factor).
-- This identity is what lets the analysis split share changes into capacity and demand parts.
select route_id, month_start
from {{ ref('fct_route_month') }}
where wn_seats > 0 and rival_seats > 0 and wn_passengers + rival_passengers > 0
  and abs(
        wn_passenger_share
        - wn_seat_share * wn_load_factor
          / ((wn_passengers + rival_passengers) / (wn_seats + rival_seats))
      ) > 1e-9
