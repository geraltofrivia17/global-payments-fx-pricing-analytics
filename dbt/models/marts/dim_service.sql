-- Junk dimension: each combination of how a transfer is paid for, started, received and timed.
select distinct
    {{ surrogate_key([payment_group(), access_group(), receiving_group(), 'speed', 'is_digital']) }} as service_key,
    {{ payment_group() }} as payment_method,
    {{ access_group() }} as access_channel,
    {{ receiving_group() }} as receiving_method,
    speed,
    case speed when 'Less than one hour' then 1 when 'Same day' then 2 when 'Next day' then 3
        when '2 days' then 4 when '3-5 days' then 5 when '6 days or more' then 6 else 9 end as speed_order,
    case when is_digital then 'Digital' when not is_digital then 'Not digital' else 'Not recorded' end
        as digital_status
from {{ ref('int_transfer_quotes') }}
