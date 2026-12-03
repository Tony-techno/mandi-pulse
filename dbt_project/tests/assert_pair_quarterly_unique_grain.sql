select commodity_code, district, market_a, market_b, quarter_start, count(*) as n
from {{ ref('fct_pair_gap_quarterly') }}
group by 1, 2, 3, 4, 5
having count(*) > 1
