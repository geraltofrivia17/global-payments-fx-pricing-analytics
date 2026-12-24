{# Groups the source's 26 payment and 22 access combinations into readable categories. #}
{% macro payment_group() -%}
    case
        when payment_instrument_source is null then 'Not recorded (before 2016 Q2)'
        when payment_instrument_source like '%,%'
            and lower(payment_instrument_source) not in ('credit card,debit card') then 'Several methods'
        when lower(payment_instrument_source) like '%card%' then 'Card'
        when payment_instrument_source = 'Bank account transfer' then 'Bank account'
        when payment_instrument_source = 'Mobile money' then 'Mobile money'
        when payment_instrument_source = 'Cash' then 'Cash'
        else 'Several methods'
    end
{%- endmacro %}

{% macro access_group() -%}
    case
        when access_point_source is null then 'Not recorded'
        when access_point_source like '%,%' then 'Several channels'
        when access_point_source in ('Internet', 'Mobile phone') then 'Online'
        when access_point_source = 'Agent' then 'Agent'
        when access_point_source = 'Bank branch' then 'Bank branch'
        when access_point_source like 'Post Office%' then 'Post office'
        else 'Other channel'
    end
{%- endmacro %}

{% macro receiving_group() -%}
    case
        when pickup_method_source is null then 'Not recorded'
        when source_sheet = 'to_2016q1' and pickup_method_source <> 'Cash'
            and lower(pickup_method_source) like '%cash%' then 'Several methods'
        when lower(pickup_method_source) like 'bank account%' then 'Bank account'
        when lower(pickup_method_source) like 'own/partner%' then 'Bank account'
        when pickup_method_source = 'Cash' then 'Cash'
        when lower(pickup_method_source) like 'mobile%' then 'Mobile wallet'
        else 'Other method'
    end
{%- endmacro %}
