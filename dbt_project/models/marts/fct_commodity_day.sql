with f as (

    select *
    from {{ ref('fct_daily_prices') }}
    where modal_price is not null

),

agg as (

    select
        arrival_date,
        commodity_code,
        variety,
        grade,
        count(distinct market)                                                         as n_markets,
        round((percentile_cont(0.50) within group (order by modal_price))::numeric, 2) as median_modal_price,
        round((percentile_cont(0.25) within group (order by modal_price))::numeric, 2) as p25_modal_price,
        round((percentile_cont(0.75) within group (order by modal_price))::numeric, 2) as p75_modal_price,
        round((percentile_cont(0.10) within group (order by modal_price))::numeric, 2) as p10_modal_price,
        round((percentile_cont(0.90) within group (order by modal_price))::numeric, 2) as p90_modal_price
    from f
    group by 1, 2, 3, 4

)

select
    *,
    n_markets >= {{ var('min_markets_for_metric') }} as is_reliable,
    case
        when median_modal_price > 0
            then round((p75_modal_price - p25_modal_price) / median_modal_price, 4)
    end as price_spread_ratio
from agg
