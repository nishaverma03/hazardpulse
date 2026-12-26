{% snapshot events_history %}
{{ config(target_schema='analytics', unique_key='event_id', strategy='check',
          check_cols=['title', 'magnitude', 'lat', 'lon']) }}
select * from {{ source('app', 'events') }}
{% endsnapshot %}
