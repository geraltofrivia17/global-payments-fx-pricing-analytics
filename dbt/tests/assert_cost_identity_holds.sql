-- Fee % + FX margin % = total %. A handful of source rows break it (they are flagged);
-- more than 0.2% would mean a parsing or definition error on our side.
select avg(cast(is_cost_identity_broken as integer)) as broken_share
from {{ ref('fct_transfer_pricing') }}
having broken_share > 0.002
