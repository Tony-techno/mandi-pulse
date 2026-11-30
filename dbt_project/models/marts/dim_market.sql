with s as (

    select * from {{ ref('stg_agmarknet_prices') }}

),

labels as (

    select
        market_clean as market,
        district,
        count(*)          as n_rows,
        max(arrival_date) as last_day
    from s
    group by 1, 2

),

latest as (

    select distinct on (market) market, district as current_district
    from labels
    order by market, last_day desc, n_rows desc

),

totals as (

    select
        market_clean                  as market,
        count(*)                      as n_rows,
        min(arrival_date)             as first_seen,
        max(arrival_date)             as last_seen,
        count(distinct district)      as n_district_labels,
        count(distinct s.market)      as n_name_spellings
    from s
    group by 1

)

select
    t.market,
    l.current_district,
    t.n_district_labels,
    t.n_name_spellings,
    t.n_rows,
    t.first_seen,
    t.last_seen
from totals t
join latest l using (market)
