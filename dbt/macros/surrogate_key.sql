{# Stable text key from several columns; nulls are kept distinct from empty strings. #}
{% macro surrogate_key(columns) -%}
    md5(concat_ws('|'{% for c in columns %}, coalesce(cast({{ c }} as varchar), '~'){% endfor %}))
{%- endmacro %}
