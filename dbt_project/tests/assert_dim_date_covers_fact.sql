select distinct f.arrival_date
from {{ ref('fct_daily_prices') }} f
left join {{ ref('dim_date') }} d on d.date_day = f.arrival_date
where d.date_day is null
