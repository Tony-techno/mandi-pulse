select
    s.commodity_code, s.district, s.market_a, s.market_b,
    s.days_before + s.days_after as split_days,
    g.common_days
from {{ ref('fct_pair_gap_split') }} s
left join {{ ref('fct_market_pair_gaps') }} g
  on g.commodity_code = s.commodity_code
 and g.district = s.district
 and g.market_a = s.market_a
 and g.market_b = s.market_b
where g.common_days is null
   or s.days_before + s.days_after <> g.common_days
