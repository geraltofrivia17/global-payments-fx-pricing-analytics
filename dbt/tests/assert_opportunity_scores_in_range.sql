select * from {{ ref('fct_pricing_opportunity') }}
where opportunity_score not between 0 and 100 or score_cost_level not between 0 and 100
