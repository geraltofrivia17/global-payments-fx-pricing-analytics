select amount_usd, 'US$' || amount_usd as amount_label
from (values (200), (500)) as t(amount_usd)
