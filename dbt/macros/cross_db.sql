{# Small helpers so the models run unchanged on DuckDB and BigQuery. #}

{% macro month_start(year_col, month_col) -%}
  {%- if target.type == 'bigquery' -%}
    date(cast({{ year_col }} as int64), cast({{ month_col }} as int64), 1)
  {%- else -%}
    make_date(cast({{ year_col }} as integer), cast({{ month_col }} as integer), 1)
  {%- endif -%}
{%- endmacro %}

{% macro safe_div(num, den) -%}
  {%- if target.type == 'bigquery' -%}
    safe_divide({{ num }}, {{ den }})
  {%- else -%}
    ({{ num }}) / nullif({{ den }}, 0)
  {%- endif -%}
{%- endmacro %}

{% macro months_between(later, earlier) -%}
  {# whole calendar months from `earlier` to `later` (both month-start dates) #}
  ((extract(year from {{ later }}) - extract(year from {{ earlier }})) * 12
    + extract(month from {{ later }}) - extract(month from {{ earlier }}))
{%- endmacro %}

{% macro int_type() -%}
  {{ 'int64' if target.type == 'bigquery' else 'bigint' }}
{%- endmacro %}

{% macro float_type() -%}
  {{ 'float64' if target.type == 'bigquery' else 'double' }}
{%- endmacro %}

{% macro string_type() -%}
  {{ 'string' if target.type == 'bigquery' else 'varchar' }}
{%- endmacro %}
