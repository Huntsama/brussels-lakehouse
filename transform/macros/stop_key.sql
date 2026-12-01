{#- The live feed and the GTFS timetable spell the same stop differently: "0473F" in GTFS is "473" live.
    Drop the trailing platform letter and leading zeros so both sides meet on one key. -#}
{% macro stop_key(col) -%}
    ltrim(regexp_replace({{ col }}, '[A-Z]$', ''), '0')
{%- endmacro %}
