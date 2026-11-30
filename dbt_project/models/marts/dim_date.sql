with bounds as (

    select min(arrival_date) as first_day, max(arrival_date) as last_day
    from {{ ref('fct_daily_prices') }}

),

cal as (

    select generate_series(first_day, last_day, interval '1 day')::date as date_day
    from bounds

)

select
    date_day,
    extract(year  from date_day)::int                  as year,
    extract(month from date_day)::int                  as month,
    to_char(date_day, 'Mon')                           as month_name,
    extract(day   from date_day)::int                  as day_of_month,
    extract(doy   from date_day)::int                  as day_of_year,
    extract(isodow from date_day)::int                 as iso_day_of_week,
    to_char(date_day, 'Dy')                            as day_name,
    extract(isodow from date_day)::int >= 6            as is_weekend,
    date_trunc('week',  date_day)::date                as week_start,
    date_trunc('month', date_day)::date                as month_start,
    date_day >= date '{{ var("source_change_date") }}' as is_after_source_change
from cal
