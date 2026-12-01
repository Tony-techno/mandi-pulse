select s.n_metric, f.n_fact
from (select sum(n_markets) as n_metric from {{ ref('fct_commodity_day') }}) s,
     (select count(*) as n_fact from {{ ref('fct_daily_prices') }} where modal_price is not null) f
where s.n_metric <> f.n_fact
