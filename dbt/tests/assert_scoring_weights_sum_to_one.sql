select scenario, sum(weight) as total from {{ ref('scoring_weights') }}
group by scenario having abs(sum(weight) - 1) > 1e-9
