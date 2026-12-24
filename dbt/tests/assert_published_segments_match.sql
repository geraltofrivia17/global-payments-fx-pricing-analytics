-- At most two of the remaining published figures may differ (both listed in docs/known_limitations.md).
{{ config(enabled=var('full_source')) }}
select count(*) as differing from {{ ref('rpt_published_reconciliation') }}
where status <> 'Matches'
having differing > 2
