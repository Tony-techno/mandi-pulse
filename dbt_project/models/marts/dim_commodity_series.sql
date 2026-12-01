with combo as (

    select
        commodity_code,
        variety,
        grade,
        count(*)                              as days_reported,
        count(*) filter (where is_reliable)   as days_reliable,
        round(avg(n_markets), 1)              as avg_markets,
        min(arrival_date)                     as first_day,
        max(arrival_date)                     as last_day
    from {{ ref('fct_commodity_day') }}
    group by 1, 2, 3

),

ranked as (

    select
        *,
        row_number() over (
            partition by commodity_code
            order by days_reliable desc, avg_markets desc, variety, grade
        ) as rn
    from combo

),

ref as (

    select * from ranked where rn = 1

),

moves as (

    select
        f.commodity_code,
        f.arrival_date,
        f.median_modal_price,
        lag(f.median_modal_price) over w as prev_price,
        lag(f.arrival_date) over w       as prev_date
    from {{ ref('fct_commodity_day') }} f
    join ref r
      on r.commodity_code = f.commodity_code and r.variety = f.variety and r.grade = f.grade
    where f.is_reliable
    window w as (partition by f.commodity_code order by f.arrival_date)

),

jumps as (

    select
        commodity_code,
        count(*)                                                                   as day_pairs,
        count(*) filter (where abs(median_modal_price - prev_price) / prev_price > 0.2) as jumps_over_20pct
    from moves
    where arrival_date - prev_date = 1 and prev_price > 0
    group by 1

)

select
    r.commodity_code,
    c.display_name,
    r.variety                                                       as reference_variety,
    r.grade                                                         as reference_grade,
    r.days_reported,
    r.days_reliable,
    r.avg_markets,
    r.first_day,
    r.last_day,
    r.days_reliable >= {{ var('min_days_for_modeling') }}           as is_modelable,
    coalesce(j.day_pairs, 0)                                        as day_pairs,
    coalesce(j.jumps_over_20pct, 0)                                 as jumps_over_20pct,
    case when coalesce(j.day_pairs, 0) > 0
         then round(j.jumps_over_20pct::numeric / j.day_pairs, 4) end as jump_share,
    case
        when coalesce(j.day_pairs, 0) < 100 then 'insufficient'
        when j.jumps_over_20pct::numeric / j.day_pairs <= {{ var('tier_smooth_max_jump_share') }} then 'smooth'
        when j.jumps_over_20pct::numeric / j.day_pairs <= {{ var('tier_moderate_max_jump_share') }} then 'moderate'
        else 'volatile'
    end                                                             as quality_tier
from ref r
join {{ ref('dim_commodity') }} c on c.commodity_code = r.commodity_code
left join jumps j on j.commodity_code = r.commodity_code
