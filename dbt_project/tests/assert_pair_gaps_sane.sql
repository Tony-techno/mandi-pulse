select *
from {{ ref('fct_market_pair_gaps') }}
where market_a >= market_b
   or share_a_higher < 0 or share_a_higher > 1
   or common_days < 1
   or (is_persistent and not is_analysed)
