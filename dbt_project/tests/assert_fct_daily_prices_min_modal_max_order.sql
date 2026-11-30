{{ config(severity='warn') }}

select arrival_date, market, commodity_code, variety, grade, min_price, modal_price, max_price
from {{ ref('fct_daily_prices') }}
where min_price is not null and max_price is not null and modal_price is not null
  and (min_price > max_price or modal_price < min_price or modal_price > max_price)
