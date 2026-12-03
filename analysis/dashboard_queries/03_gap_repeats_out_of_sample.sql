select
    'Persistent before (' || count(*) filter (where persistent_before) || ' pairs)' as starting_group,
    round(100.0 * count(*) filter (where persistent_before and persistent_after and same_direction)
          / nullif(count(*) filter (where persistent_before), 0), 1) as pct_persistent_after
from marts.fct_pair_gap_split
union all
select
    'Not persistent before (' || count(*) filter (where not persistent_before) || ' pairs)',
    round(100.0 * count(*) filter (where not persistent_before and persistent_after)
          / nullif(count(*) filter (where not persistent_before), 0), 1)
from marts.fct_pair_gap_split
