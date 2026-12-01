select commodity_code, district, market_a, market_b, count(*) as n
from {{ ref('fct_market_pair_gaps') }}
group by 1, 2, 3, 4
having count(*) > 1
