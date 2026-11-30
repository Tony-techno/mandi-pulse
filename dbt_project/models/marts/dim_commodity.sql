with names as (

    select
        commodity_code,
        commodity_name_raw as name,
        count(*)           as n_rows,
        min(arrival_date)  as first_day,
        max(arrival_date)  as last_day
    from {{ ref('stg_agmarknet_prices') }}
    group by 1, 2

),

ranked as (

    select
        *,
        n_rows::numeric / sum(n_rows) over (partition by commodity_code) as share,
        row_number() over (partition by commodity_code order by n_rows desc) as rank_by_rows
    from names

),

eligible as (

    select * from ranked where share >= 0.05 or rank_by_rows = 1

),

picked as (

    select
        *,
        row_number() over (partition by commodity_code order by last_day desc, n_rows desc) as rn
    from eligible

),

per_code as (

    select
        commodity_code,
        count(*)       as n_name_variants,
        sum(n_rows)    as total_rows,
        min(first_day) as first_seen,
        max(last_day)  as last_seen
    from names
    group by 1

),

canonical as (

    select commodity_code, name as canonical_name from picked where rn = 1

)

select
    c.commodity_code,
    c.canonical_name,
    case
        when count(*) over (partition by lower(c.canonical_name)) > 1
            then c.canonical_name || ' (code ' || c.commodity_code || ')'
        else c.canonical_name
    end as display_name,
    p.n_name_variants,
    p.total_rows,
    p.first_seen,
    p.last_seen
from canonical c
join per_code p using (commodity_code)
