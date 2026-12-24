-- If a corridor is in the most expensive quartile this quarter, where is it four observed quarters on?
-- Each row is a starting quartile and adds to 100%.
set search_path = 'marts';

with moves as (
    select
        s.cost_quartile as starting_quartile,
        lead(s.cost_quartile, 4) over (
            partition by s.corridor_key order by d.period_index
        ) as later_quartile
    from fct_corridor_summary as s
    inner join dim_date as d using (period_key)
    where s.amount_usd = 200 and s.is_amount_comparable and d.year >= 2016
),

shares as (
    select
        starting_quartile,
        'q' || later_quartile as later,
        100.0 * count(*) / sum(count(*)) over (partition by starting_quartile) as pct
    from moves
    where later_quartile is not null
    group by starting_quartile, later_quartile
)

select
    case starting_quartile when 1 then '1 cheapest' when 4 then '4 most expensive' else cast(starting_quartile as varchar) end
        as starting_quartile,
    round(sum(pct) filter (where later = 'q1'), 1) as ends_in_cheapest,
    round(sum(pct) filter (where later = 'q2'), 1) as ends_in_second,
    round(sum(pct) filter (where later = 'q3'), 1) as ends_in_third,
    round(sum(pct) filter (where later = 'q4'), 1) as ends_in_most_expensive
from shares
group by shares.starting_quartile
order by 1;
