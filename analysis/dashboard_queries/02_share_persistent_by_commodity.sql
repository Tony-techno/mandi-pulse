select
    display_name || ' (' || count(*) filter (where is_analysed) || ' pairs)' as commodity,
    count(*) filter (where is_analysed) as pairs_analysed,
    count(*) filter (where is_persistent) as persistent_pairs,
    round(100.0 * count(*) filter (where is_persistent) / nullif(count(*) filter (where is_analysed), 0), 1) as pct_persistent
from marts.fct_market_pair_gaps
group by display_name
having count(*) filter (where is_analysed) > 0
order by pct_persistent desc
