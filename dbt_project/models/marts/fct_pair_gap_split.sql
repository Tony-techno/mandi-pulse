-- Same filters as fct_market_pair_gaps, but each pair is measured separately before and
-- after the source change date, to test whether a persistent gap repeats out of sample.
with ser as (

    select commodity_code, display_name, reference_variety, reference_grade
    from {{ ref('dim_commodity_series') }}
    where is_modelable and quality_tier = 'smooth'

),

p as (

    select
        s.commodity_code,
        s.display_name,
        f.arrival_date,
        f.market,
        m.current_district as district,
        f.modal_price,
        (f.arrival_date >= date '{{ var("source_change_date") }}') as after_change
    from {{ ref('fct_daily_prices') }} f
    join ser s
      on s.commodity_code = f.commodity_code
     and s.reference_variety = f.variety
     and s.reference_grade = f.grade
    join {{ ref('dim_market') }} m on m.market = f.market
    where f.modal_price is not null
      and not f.has_extreme_price
      and not f.has_zero_price

),

halves as (

    select
        a.commodity_code,
        a.display_name,
        a.district,
        a.market as market_a,
        b.market as market_b,
        a.after_change,
        count(*) as days,
        percentile_cont(0.5) within group (order by (a.modal_price - b.modal_price) / b.modal_price) as med_gap,
        avg((a.modal_price > b.modal_price)::int) as share_a_higher
    from p a
    join p b
      on a.commodity_code = b.commodity_code
     and a.district = b.district
     and a.arrival_date = b.arrival_date
     and a.market < b.market
    group by 1, 2, 3, 4, 5, 6

),

pre as (

    select * from halves
    where not after_change and days >= {{ var('min_shared_days_per_period') }}

),

post as (

    select * from halves
    where after_change and days >= {{ var('min_shared_days_per_period') }}

)

select
    pre.commodity_code,
    pre.display_name,
    pre.district,
    pre.market_a,
    pre.market_b,
    pre.days                                              as days_before,
    round(pre.med_gap::numeric, 4)                        as gap_before,
    round(pre.share_a_higher::numeric, 4)                 as share_a_higher_before,
    post.days                                             as days_after,
    round(post.med_gap::numeric, 4)                       as gap_after,
    round(post.share_a_higher::numeric, 4)                as share_a_higher_after,
    (abs(pre.med_gap) >= {{ var('persistent_min_gap') }}
     and (pre.share_a_higher >= {{ var('persistent_direction_share') }}
          or pre.share_a_higher <= 1 - {{ var('persistent_direction_share') }}))   as persistent_before,
    (abs(post.med_gap) >= {{ var('persistent_min_gap') }}
     and (post.share_a_higher >= {{ var('persistent_direction_share') }}
          or post.share_a_higher <= 1 - {{ var('persistent_direction_share') }}))  as persistent_after,
    (sign(pre.med_gap) = sign(post.med_gap))              as same_direction,
    case when pre.med_gap <> 0
         then round((abs(post.med_gap) / abs(pre.med_gap))::numeric, 4) end        as gap_ratio_after_to_before
from pre
join post
  on post.commodity_code = pre.commodity_code
 and post.district = pre.district
 and post.market_a = pre.market_a
 and post.market_b = pre.market_b
