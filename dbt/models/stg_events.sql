select * from {{ source('app', 'events') }}
where lat between -90 and 90 and lon between -180 and 180
