-- Had the score been used each year from 2015 to 2024, would its top 20 corridors still have been
-- open a year later, and would ranking on cost alone have done as well? Each ranking sees only
-- surveys up to its own starting quarter. Rules: docs/backtest_protocol.md.
set search_path = 'marts';

with facts as (
    select
        s.corridor_key, d.period_index, d.year, c.sending_iso3, c.receiving_iso3,
        s.median_provider_cost_pct as cost, s.customer_gap_pts as gap, s.provider_count as providers,
        s.distorted_share, s.premium_to_corridor_median_pts > 1e-9 as is_expensive
    from fct_corridor_summary as s
    inner join dim_corridor as c using (corridor_key)
    inner join dim_date as d using (period_key)
    where s.amount_usd = 200
),

-- Survey amount in US$ at the official rate of the last complete year before the survey
quoted as (
    select f.corridor_key, d.period_index, d.year, f.sending_iso3, f.sending_currency, median(f.amount_lcu) as amount_lcu
    from fct_transfer_pricing as f
    inner join dim_date as d using (period_key)
    where f.amount_usd = 200 and f.is_headline and not f.is_currency_label_suspect
    group by f.corridor_key, d.period_index, d.year, f.sending_iso3, f.sending_currency
    qualify row_number() over (partition by f.corridor_key, d.period_index order by count(*) desc, f.sending_currency) = 1
),

valued as (
    select
        q.corridor_key, q.period_index,
        abs(case when q.sending_currency = 'USD' then q.amount_lcu else q.amount_lcu / r.lcu_per_usd end / 200 - 1) <= 0.30 as is_near
    from quoted as q
    asof left join raw.wdi_exchange_rates as r on q.sending_iso3 = r.iso3 and q.year - 1 >= r.year
),

history as (select f.*, coalesce(v.is_near, false) as is_near from facts as f left join valued as v using (corridor_key, period_index)),

origins as (select period_index as origin, year as origin_year from dim_date
where quarter = 2 and year between 2015 and 2024
),

inflows as (
    select coalesce(a.iso3, c.iso3) as iso3, r.year, max(r.usd_million) as inflow
    from staging.stg_wb__remittance_inflows as r
    left join seeds.flow_country_aliases as a using (country_name)
    left join staging.stg_rpw__countries as c on r.country_name = c.country_name and c.iso3 <> 'ZAR'
    group by all
),

factors as (
    select
        o.origin, o.origin_year, h.corridor_key,
        round(avg(h.cost) filter (where h.period_index > o.origin - 4), 9) as cost,
        round(avg(h.gap) filter (where h.period_index > o.origin - 4), 9) as gap,
        round(avg(h.providers) filter (where h.period_index > o.origin - 4), 9) as providers,
        round(avg(cast(h.is_expensive as integer)), 9) as persistence,
        round(arg_max(i.inflow, i.year), 9) as inflow
    from origins as o
    inner join history as h
        on h.period_index between o.origin - 11 and o.origin
    left join inflows as i
        on h.receiving_iso3 = i.iso3 and i.year between o.origin_year - 4 and o.origin_year - 2
    group by all
    having count(distinct h.period_index) filter (where h.period_index > o.origin - 4) = 4
        and bool_and(h.is_near) filter (where h.period_index > o.origin - 4)
        and round(avg(h.distorted_share) filter (where h.period_index > o.origin - 4), 9) <= 0.05
        and avg(h.providers) filter (where h.period_index > o.origin - 4) >= 4
        and arg_max(i.inflow, i.year) is not null
),

scored as (
    select
        *,
        percent_rank() over by_cost as cost_score,
        0.20 * percent_rank() over by_cost
        + 0.40 * percent_rank() over (partition by origin order by persistence)
        + 0.20 * percent_rank() over (partition by origin order by gap)
        + 0.10 * percent_rank() over (partition by origin order by providers desc)
        + 0.10 * percent_rank() over (partition by origin order by inflow) as evidence_led_score,
        0.40 * percent_rank() over by_cost
        + 0.25 * percent_rank() over (partition by origin order by persistence)
        + 0.25 * percent_rank() over (partition by origin order by gap)
        + 0.05 * percent_rank() over (partition by origin order by providers desc)
        + 0.05 * percent_rank() over (partition by origin order by inflow) as affordability_score
    from factors
    window by_cost as (partition by origin order by cost)
),

picked as (
    select
        *,
        row_number() over (partition by origin order by round(evidence_led_score, 11) desc, corridor_key) <= 20 as by_score,
        row_number() over (partition by origin order by round(cost_score, 11) desc, corridor_key) <= 20 as by_cost,
        row_number() over (partition by origin order by round(affordability_score, 11) desc, corridor_key) <= 20 as by_affordability
    from scored
),

-- A corridor counts as open when it is in the most expensive quarter and its gap is at least the middle one
later as (
    select
        p.origin, p.origin_year, p.corridor_key, p.by_score, p.by_cost, p.by_affordability,
        h.cost >= quantile_cont(h.cost, 0.75) over w and h.gap >= median(h.gap) over w as is_open
    from picked as p
    inner join history as h on p.corridor_key = h.corridor_key and h.period_index = p.origin + 4
    where h.is_near and h.providers >= 4 and h.distorted_share <= 0.05
    window w as (partition by p.origin)
)

select
    coalesce(cast(origin_year as varchar), 'All') as starting_year,
    count(*) as corridors_measured,
    round(100 * avg(cast(is_open as integer)), 1) as chance_pct,
    round(100 * avg(cast(is_open as integer)) filter (where by_cost), 1) as cost_alone_pct,
    round(100 * avg(cast(is_open as integer)) filter (where by_score), 1) as evidence_led_pct,
    round(100 * avg(cast(is_open as integer)) filter (where by_affordability), 1) as affordability_pct
from later
group by grouping sets ((origin_year), ())
order by starting_year;
