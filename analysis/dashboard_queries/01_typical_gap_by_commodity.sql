select
    display_name as commodity,
    round((percentile_cont(0.5) within group (order by abs(median_gap_pct)) filter (where is_analysed))::numeric * 100, 1) as "Median gap (%)",
    round((percentile_cont(0.9) within group (order by abs(median_gap_pct)) filter (where is_analysed))::numeric * 100, 1) as "90th percentile gap (%)"
from marts.fct_market_pair_gaps
group by 1
having count(*) filter (where is_analysed) > 0
order by "Median gap (%)" desc
