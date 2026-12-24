{# Provider names differ by case, accents, spaces and punctuation; this removes all four. #}
{% macro squash_name(column) -%}
    regexp_replace(lower(strip_accents({{ column }})), '[^a-z0-9]', '', 'g')
{%- endmacro %}
