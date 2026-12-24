select distinct
    md5(provider_type) as provider_type_key,
    provider_type,
    comparison_group
from {{ ref('provider_types') }}
