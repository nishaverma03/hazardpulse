{{ config(materialized='incremental', unique_key='month', incremental_strategy='delete+insert') }}

-- Only recalculate months that received new or revised rows
select date_trunc('month', event_time) as month, count(*) as quakes,
       max(magnitude) as max_magnitude, max(loaded_at) as loaded_at
from {{ source('history', 'quake_history') }}
{% if is_incremental() %}
where date_trunc('month', event_time) in (
    select date_trunc('month', event_time) from {{ source('history', 'quake_history') }}
    where loaded_at > (select coalesce(max(loaded_at), '1970-01-01') from {{ this }}))
{% endif %}
group by 1
