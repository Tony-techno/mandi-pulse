select commodity_code, district, market_a, market_b, count(*) as n
from {{ ref('fct_pair_gap_split') }}
group by 1, 2, 3, 4
having count(*) > 1
