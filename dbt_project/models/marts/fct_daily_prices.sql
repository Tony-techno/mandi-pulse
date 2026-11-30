with s as (

    select * from {{ ref('stg_agmarknet_prices') }}

),

reports as (

    select
        arrival_date,
        state,
        market_clean        as market,
        commodity_code,
        variety,
        grade,
        min_price,
        max_price,
        modal_price,
        count(*)                      as n_copies,
        bool_or(flag_zero_price)      as flag_zero_price,
        bool_or(flag_extreme_price)   as flag_extreme_price,
        bool_or(flag_unparseable_price) as flag_unparseable_price
    from s
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9

),

collapsed as (

    select
        arrival_date,
        state,
        market,
        commodity_code,
        variety,
        grade,
        sum(n_copies)                                                                  as n_source_rows,
        count(*)                                                                       as n_reports,
        round((percentile_cont(0.5) within group (order by min_price))::numeric, 2)    as min_price,
        round((percentile_cont(0.5) within group (order by max_price))::numeric, 2)    as max_price,
        round((percentile_cont(0.5) within group (order by modal_price))::numeric, 2)  as modal_price,
        min(modal_price)                                                               as modal_price_low,
        max(modal_price)                                                               as modal_price_high,
        count(distinct modal_price) > 1                                                as has_conflict,
        bool_or(flag_zero_price)                                                       as has_zero_price,
        bool_or(flag_extreme_price)                                                    as has_extreme_price,
        bool_or(flag_unparseable_price)                                                as has_unparseable_price
    from reports
    group by 1, 2, 3, 4, 5, 6

)

select
    *,
    case
        when n_reports > 1 and modal_price_low > 0
            then round((modal_price_high - modal_price_low) / modal_price_low, 4)
    end as price_gap_pct,
    coalesce(
        n_reports > 1 and modal_price_low > 0
        and (modal_price_high - modal_price_low) / modal_price_low > {{ var('large_gap_threshold') }},
        false
    ) as flag_large_gap,
    coalesce(modal_price < min_price or modal_price > max_price, false) as flag_modal_outside_range
from collapsed
