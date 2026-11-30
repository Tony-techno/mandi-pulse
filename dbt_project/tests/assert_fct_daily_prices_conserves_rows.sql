select
    (select sum(n_source_rows) from {{ ref('fct_daily_prices') }}) as fact_source_rows,
    (select count(*) from {{ ref('stg_agmarknet_prices') }})       as staging_rows
where (select sum(n_source_rows) from {{ ref('fct_daily_prices') }})
   <> (select count(*) from {{ ref('stg_agmarknet_prices') }})
