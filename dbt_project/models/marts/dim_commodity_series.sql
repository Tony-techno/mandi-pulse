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
    r.days_reliable >= {{ var('min_days_for_modeling') }}           as is_modelable
from ranked r
join {{ ref('dim_commodity') }} c on c.commodity_code = r.commodity_code
where r.rn = 1
