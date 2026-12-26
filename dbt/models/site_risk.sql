select s.name as site, count(e.event_id) as nearby_events,
       max(e.magnitude) as max_magnitude
from {{ source('app', 'sites') }} s
left join {{ ref('stg_events') }} e on ST_DWithin(
    ST_MakePoint(e.lon, e.lat)::geography,
    ST_MakePoint(s.lon, s.lat)::geography, s.radius_km * 1000)
group by s.name
