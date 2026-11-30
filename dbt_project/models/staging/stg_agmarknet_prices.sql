with src as (

    select * from {{ source('raw', 'agmarknet_prices') }}

),

typed as (

    select
        to_date(arrival_date_raw, 'DD/MM/YYYY')              as arrival_date,
        btrim(state)                                          as state,
        btrim(district)                                       as district,
        btrim(market)                                         as market,
        btrim(regexp_replace(btrim(market), '\s*APMC\s*$', '', 'i'))   as market_clean,
        btrim(commodity_code)                                 as commodity_code,
        regexp_replace(btrim(commodity), '\s+', ' ', 'g')     as commodity_name_raw,
        btrim(variety)                                        as variety,
        btrim(grade)                                          as grade,
        {{ safe_numeric('min_price') }}                       as min_price_raw,
        {{ safe_numeric('max_price') }}                       as max_price_raw,
        {{ safe_numeric('modal_price') }}                     as modal_price_raw,
        extracted_at,
        s3_key
    from src

),

cleaned as (

    select
        *,
        nullif(min_price_raw, 0)    as min_price,
        nullif(max_price_raw, 0)    as max_price,
        nullif(modal_price_raw, 0)  as modal_price
    from typed

)

select
    arrival_date,
    state,
    district,
    market,
    market_clean,
    commodity_code,
    commodity_name_raw,
    variety,
    grade,
    min_price,
    max_price,
    modal_price,
    coalesce(min_price_raw = 0 or max_price_raw = 0 or modal_price_raw = 0, false)         as flag_zero_price,
    coalesce(min_price > max_price, false)                                                  as flag_min_gt_max,
    coalesce(modal_price < min_price or modal_price > max_price, false)                     as flag_modal_outside_range,
    coalesce(greatest(min_price, max_price, modal_price) > {{ var('extreme_price_threshold') }}, false) as flag_extreme_price,
    (min_price_raw is null or max_price_raw is null or modal_price_raw is null)             as flag_unparseable_price,
    extracted_at,
    s3_key
from cleaned
