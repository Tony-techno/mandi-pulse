select arrival_date, commodity_code, variety, grade, count(*) as n
from {{ ref('fct_commodity_day') }}
group by 1, 2, 3, 4
having count(*) > 1
