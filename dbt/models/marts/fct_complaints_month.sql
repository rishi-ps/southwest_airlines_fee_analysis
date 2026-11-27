-- Consumer complaints to DOT per 100,000 passengers, by airline and month.
select
    s.month_start,
    s.carrier_code,
    c.carrier_name,
    c.carrier_type,
    s.complaints,
    s.enplanements,
    coalesce(s.complaints_per_100k, {{ safe_div('s.complaints * 100000', 's.enplanements') }}) as complaints_per_100k,
    case
        when s.month_start >= date '2026-02-01' then 'Bag fees + assigned seats'
        when s.month_start >= date '2025-06-01' then 'Bag fees'
        else 'Before'
    end as policy_period
from {{ ref('stg_complaints') }} as s
left join {{ ref('carriers') }} as c on c.carrier_code = s.carrier_code
