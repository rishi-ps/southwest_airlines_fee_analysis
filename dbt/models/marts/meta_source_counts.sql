-- Row counts of the raw sources, for reporting.
select 'flights' as source_name, count(*) as row_count,
       min(flight_date) as first_date, max(flight_date) as last_date
from {{ ref('stg_flights') }}
union all
select 't100_segments', count(*), min(month_start), max(month_start)
from {{ ref('stg_t100_segments') }}
