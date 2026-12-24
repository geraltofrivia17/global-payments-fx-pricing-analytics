-- Which providers rank well on the advertised fee but drop once the exchange rate is counted?
-- Last four observed quarters, US$200, markets where currency is converted, providers seen in at
-- least 40 market-quarters.
set search_path = 'marts';

select
    p.provider_name,
    p.main_comparison_group as provider_type,
    count(*) as market_quarters,
    round(avg(f.rank_on_fee), 1) as avg_rank_on_fee,
    round(avg(f.rank_on_total), 1) as avg_rank_on_total,
    round(avg(f.places_lost_after_fx), 1) as avg_places_lost,
    round(100 * avg(cast(f.places_lost_after_fx > 0 as integer)), 0) as pct_of_markets_losing_places,
    round(avg(f.lowest_fee_pct), 2) as avg_lowest_fee_pct,
    round(avg(f.best_offer_fx_margin_pct), 2) as avg_fx_margin_pct
from fct_provider_performance as f
inner join dim_provider as p using (provider_key)
inner join dim_date as d using (period_key)
where d.recency <= 4 and f.amount_usd = 200 and f.has_conversion
group by all
having count(*) >= 40
order by avg_places_lost desc, p.provider_name
limit 15;
