select
    arrival_date, state, district, market, commodity_code, variety, grade,
    count(*) as n
from {{ ref('fct_daily_prices') }}
group by 1, 2, 3, 4, 5, 6, 7
having count(*) > 1
