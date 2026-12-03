with s as (
    select commodity_code, district, market_a, market_b, sum(days) as quarter_days
    from {{ ref('fct_pair_gap_quarterly') }}
    group by 1, 2, 3, 4
)
select
    coalesce(s.commodity_code, g.commodity_code) as commodity_code,
    coalesce(s.market_a, g.market_a) as market_a,
    coalesce(s.market_b, g.market_b) as market_b,
    s.quarter_days,
    g.common_days
from s
full outer join {{ ref('fct_market_pair_gaps') }} g
  on g.commodity_code = s.commodity_code
 and g.district = s.district
 and g.market_a = s.market_a
 and g.market_b = s.market_b
where s.quarter_days is null
   or g.common_days is null
   or s.quarter_days <> g.common_days
