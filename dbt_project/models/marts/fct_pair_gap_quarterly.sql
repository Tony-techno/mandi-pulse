-- Same filters as fct_market_pair_gaps, split by calendar quarter.
-- All quarters are kept; enough_days marks the ones with a usable number of shared days.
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
        f.modal_price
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

q as (

    select
        a.commodity_code,
        a.display_name,
        a.district,
        a.market as market_a,
        b.market as market_b,
        date_trunc('quarter', a.arrival_date)::date as quarter_start,
        count(*) as days,
        round((percentile_cont(0.5) within group (order by (a.modal_price - b.modal_price) / b.modal_price))::numeric, 4) as median_gap_pct,
        round(avg((a.modal_price > b.modal_price)::int)::numeric, 4) as share_a_higher
    from p a
    join p b
      on a.commodity_code = b.commodity_code
     and a.district = b.district
     and a.arrival_date = b.arrival_date
     and a.market < b.market
    group by 1, 2, 3, 4, 5, 6

)

select
    *,
    days >= {{ var('min_shared_days_per_quarter') }} as enough_days
from q
