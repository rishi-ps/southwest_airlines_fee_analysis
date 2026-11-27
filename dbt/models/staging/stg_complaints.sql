select
    cast(month as date)                              as month_start,
    carrier_code,
    cast(complaints as {{ float_type() }})           as complaints,
    cast(enplanements as {{ float_type() }})         as enplanements,
    cast(complaints_per_100k as {{ float_type() }})  as complaints_per_100k,
    source_file
from {{ source('raw', 'complaints') }}
