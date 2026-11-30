select count(*) as n_days, max(date_day) - min(date_day) + 1 as span_days
from {{ ref('dim_date') }}
having count(*) <> max(date_day) - min(date_day) + 1
