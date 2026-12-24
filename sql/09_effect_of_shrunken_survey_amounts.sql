-- The survey fixed each country's local amount in 2009. Where the currency has since fallen,
-- "US$200" is now far less, and fixed fees look huge. How much does that move the averages?
--   published:   every service at the nominal US$200 tier
--   like_for_like: only services whose amount is really worth US$140 to US$260 today, using the
--                US$500 tier where that is the one now worth about US$200
set search_path = 'marts';

select
    coalesce(c.receiving_region, 'All regions') as receiving_region,
    count(*) filter (where f.amount_usd = 200) as services_published,
    round(avg(f.total_cost_pct) filter (where f.amount_usd = 200), 2) as published_pct,
    count(*) filter (where f.is_real_200) as services_like_for_like,
    round(avg(f.total_cost_pct) filter (where f.is_real_200), 2) as like_for_like_pct,
    round(avg(f.total_cost_pct) filter (where f.is_real_200)
        - avg(f.total_cost_pct) filter (where f.amount_usd = 200), 2) as difference_pts
from fct_transfer_pricing as f
inner join dim_corridor as c using (corridor_key)
inner join dim_date as d using (period_key)
where f.is_headline and d.is_headline_period
group by grouping sets ((c.receiving_region), ())
order by difference_pts;
