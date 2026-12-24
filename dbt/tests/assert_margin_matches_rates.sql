-- Confirms the rate direction: margin = (interbank - applied) / interbank.
select avg(cast(abs(fx_margin_recalculated_pct - fx_margin_pct) > 0.5 as integer)) as wrong_share
from {{ ref('int_transfer_quotes') }}
where fx_margin_recalculated_pct is not null and fx_margin_pct is not null
having wrong_share > 0.01
