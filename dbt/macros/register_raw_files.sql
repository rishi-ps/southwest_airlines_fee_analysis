{# On DuckDB, point the raw schema at the downloaded files. On BigQuery the raw tables
   are loaded by src/load_bigquery.py, so nothing happens here. #}
{% macro register_raw_files() %}
  {% if target.type == 'duckdb' %}
    {% set raw = env_var('SW_RAW_DIR', '../data/raw') %}
    create schema if not exists raw;
    create or replace view raw.flights as
      select * from read_parquet('{{ raw }}/ontime/*.parquet');
    create or replace view raw.t100_segments as
      select * from read_parquet('{{ raw }}/t100/*.parquet', union_by_name = true);
    create or replace view raw.t100_carrier_month as
      select * from read_csv_auto('{{ raw }}/t100_carrier_month.csv', header = true);
    create or replace view raw.complaints as
      select * from read_csv('{{ raw }}/complaints.csv', header = true,
        columns = {'month': 'DATE', 'carrier_code': 'VARCHAR', 'complaints': 'DOUBLE',
                   'enplanements': 'DOUBLE', 'complaints_per_100k': 'DOUBLE', 'source_file': 'VARCHAR'});
  {% else %}
    select 1
  {% endif %}
{% endmacro %}
