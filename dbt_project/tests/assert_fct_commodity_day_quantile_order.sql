select *
from {{ ref('fct_commodity_day') }}
where not (p10_modal_price <= p25_modal_price
       and p25_modal_price <= median_modal_price
       and median_modal_price <= p75_modal_price
       and p75_modal_price <= p90_modal_price)
