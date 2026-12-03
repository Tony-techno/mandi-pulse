select
    quarter_start,
    round(median_gap_pct * 100, 1) as gap_pct
from marts.fct_pair_gap_quarterly
where display_name = 'Maize'
  and market_a = 'Dewas'
  and market_b = 'Khategaon'
  and enough_days
order by quarter_start
