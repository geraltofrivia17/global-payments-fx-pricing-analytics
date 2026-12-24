-- A provider's cheapest offer can never cost more than its own average, nor beat the market lowest.
select * from {{ ref('fct_provider_performance') }}
where best_total_cost_pct > avg_total_cost_pct + 1e-9 or premium_to_lowest_pts < -1e-9
