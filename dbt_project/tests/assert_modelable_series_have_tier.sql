select commodity_code, display_name, quality_tier
from {{ ref('dim_commodity_series') }}
where is_modelable and quality_tier = 'insufficient'
