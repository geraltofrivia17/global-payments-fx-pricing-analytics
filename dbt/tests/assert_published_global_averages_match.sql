-- Every published global average must be reproduced to two decimals.
{{ config(enabled=var('full_source')) }}
select * from {{ ref('rpt_published_reconciliation') }}
where metric = 'global_average' and (rebuilt_pct is null or abs(difference_pts) >= 0.005)
