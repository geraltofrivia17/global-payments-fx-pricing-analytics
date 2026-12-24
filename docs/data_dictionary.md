# Data dictionary

Generated from the dbt model descriptions. Percentages are stored as percentages: 6.36 means 6.36%.

## fct_transfer_pricing

Grain: one surveyed service at one transfer amount (two rows per source row). The only fact at source detail; every price measure derives from it.

| Column | Type | Meaning |
| --- | --- | --- |
| `quote_key` | varchar | Primary key: hash of service_id and amount. |
| `service_id` | varchar | Quarter plus World Bank service id. |
| `period_key` | varchar | Quarter surveyed. |
| `corridor_key` | varchar | Sending-receiving country pair. |
| `sending_iso3` | varchar | Sending country, ISO 3166-1 alpha-3. |
| `receiving_iso3` | varchar | Receiving country. |
| `provider_key` | varchar | Provider identity after name matching. |
| `provider_type_key` | varchar | Provider type recorded for this service. |
| `service_key` | varchar | Payment, access, receiving method and speed. |
| `amount_usd` | integer | Nominal survey amount, 200 or 500. |
| `sending_currency` | varchar | Currency of amount_lcu and fee_lcu. |
| `amount_lcu` | double | Amount sent in the sending currency, as fixed by the survey. |
| `fee_lcu` | double | Explicit fee in the sending currency. |
| `applied_rate` | double | Exchange rate the provider applied: receiving currency per unit of sending currency. |
| `interbank_rate` | double | Interbank rate recorded by the World Bank, same direction. |
| `fx_status` | varchar | Converted, No conversion (payout in the sending currency) or Not disclosed. |
| `fee_pct` | double | 100 x fee_lcu / amount_lcu. |
| `fx_margin_pct` | double | Published FX margin: 100 x (interbank - applied) / interbank. |
| `total_cost_pct` | double | Published total cost as a percentage of the amount sent. |
| `amount_real_usd` | double | US$ value of amount_lcu at the official average rate for the year. |
| `total_cost_usd` | double | Total cost on the nominal amount, in US$. |
| `is_headline` | boolean | World Bank basis: total present, rate disclosed, not sent from Russia. |
| `is_amount_comparable` | boolean | Real amount within 30% of the nominal tier. |
| `is_real_200` | boolean | Real amount within 30% of US$200, whichever tier. |
| `is_comparable` | boolean | Headline, comparable amount, undistorted rate and intact cost identity. Basis for cross-corridor comparison. |
| `is_rate_distorted` | boolean | FX margin below -5%: the official rate differs from the market rate. |
| `is_cost_identity_broken` | boolean | Fee plus margin differs from the published total by more than 0.05 points. |
| `is_currency_label_suspect` | boolean | US$ amount stored with a local currency code. |
| `is_repeat_offer` | boolean | Identical to an earlier row in the same quarter. |
| `headline_status` | varchar | Included, or the single reason for exclusion. |
| `collected_on` | date | Date the price was collected. |

## fct_provider_performance

Grain: quarter, corridor, amount, provider. A provider's cheapest offer, ranked against others in the same market.

| Column | Type | Meaning |
| --- | --- | --- |
| `performance_key` | varchar | Primary key. |
| `period_key` | varchar | Quarter. |
| `corridor_key` | varchar | Corridor. |
| `provider_key` | varchar | Provider. |
| `amount_usd` | integer | 200 or 500. |
| `offer_count` | bigint | Services the provider had in this market. |
| `provider_count` | bigint | Providers in this market. |
| `best_total_cost_pct` | double | Provider's lowest total cost. |
| `avg_total_cost_pct` | double | Average of the provider's offers. |
| `best_offer_fee_pct` | double | Fee part of the cheapest offer. |
| `best_offer_fx_margin_pct` | double | FX margin part of the cheapest offer. |
| `lowest_fee_pct` | double | Lowest fee on any offer: what an advert would show. |
| `market_median_cost_pct` | double | Median provider's cost in this market. |
| `market_lowest_cost_pct` | double | Lowest cost in this market. |
| `premium_to_median_pts` | double | Points above the median provider. |
| `premium_to_lowest_pts` | double | Points above the cheapest provider. |
| `rank_on_fee` | bigint | Rank by lowest fee. |
| `rank_on_total` | bigint | Rank by lowest total cost. |
| `places_lost_after_fx` | integer | rank_on_total minus rank_on_fee. Positive: looks cheaper on fees than it is. |
| `is_cheapest` | boolean | Ranked first on total cost. |
| `is_top_three` | boolean | Ranked first to third on total cost. |
| `has_conversion` | boolean | At least one offer converts currency. |
| `change_pts` | double | Change in cost since last observed here. |
| `rank_change` | integer | Change in rank since last observed here. |
| `rolling_8_stddev_pts` | double | Standard deviation of cost over the last 8 observations. |

## fct_corridor_summary

Grain: quarter, corridor, amount. Headline population.

| Column | Type | Meaning |
| --- | --- | --- |
| `corridor_summary_key` | varchar | Primary key. |
| `period_key` | varchar | Quarter. |
| `corridor_key` | varchar | Corridor. |
| `amount_usd` | integer | 200 or 500. |
| `service_count` | bigint | Services averaged. |
| `avg_total_cost_pct` | double | Simple average across services (World Bank basis). |
| `median_total_cost_pct` | double | Median service. |
| `min_total_cost_pct` | double | Cheapest service. |
| `max_total_cost_pct` | double | Most expensive service. |
| `stddev_total_cost_pts` | double | Standard deviation across services. |
| `iqr_total_cost_pts` | double | Interquartile range. |
| `avg_fee_pct` | double | Average fee. |
| `avg_fx_margin_pct` | double | Average FX margin. |
| `converted_share` | double | Share of services that convert currency. |
| `distorted_share` | double | Share of services with a distorted official rate. |
| `is_amount_comparable` | boolean | Surveyed amount still near its nominal value. |
| `amount_real_usd` | double | Real US$ value of the surveyed amount. |
| `provider_count` | bigint | Distinct providers. |
| `is_rankable` | boolean | Amount comparable, at least four providers and no distorted official rate. |
| `median_provider_cost_pct` | double | Median of provider cheapest offers. |
| `best_three_cost_pct` | double | Average of the three cheapest providers. |
| `customer_gap_pts` | double | Median provider minus best three: a potential, not realised, saving. |
| `all_corridor_median_pct` | double | Median corridor in that quarter. |
| `premium_to_corridor_median_pts` | double | Corridor average minus the median corridor. |
| `change_pts` | double | Change since the previous observed quarter. |
| `moving_avg_4_pct` | double | Average of the last four observed quarters. |
| `rank_most_expensive` | bigint | 1 is the most expensive corridor. |
| `cost_quartile` | bigint | 4 is the most expensive quartile. |

## fct_market_trends

Grain: quarter, amount, segment type, segment. Published World Bank averaging basis.

| Column | Type | Meaning |
| --- | --- | --- |
| `trend_key` | varchar | Primary key. |
| `period_key` | varchar | Quarter. |
| `amount_usd` | integer | 200 or 500. |
| `segment_type` | varchar | Which cut of the market. |
| `segment` | varchar | Segment name. |
| `service_count` | bigint | Services averaged. |
| `corridor_count` | bigint | Corridors covered. |
| `avg_total_cost_pct` | double | Average total cost. |
| `median_total_cost_pct` | double | Median total cost. |
| `avg_fee_pct` | double | Average fee. |
| `avg_fx_margin_pct` | double | Average FX margin. |
| `avg_comparable_cost_pct` | double | Average over services whose amount is still comparable. |
| `change_pts` | double | Change since the previous observed quarter. |
| `change_since_start_pts` | double | Change since the first observed quarter. |
| `moving_avg_4_pct` | double | Four-observation moving average. |
| `gap_to_sdg_target_pts` | double | Average minus the 3% UN SDG 10.c target. |

## fct_pricing_opportunity

Grain: eligible corridor and strategy scenario. A screening score under hypothetical weights, not a forecast of demand or profit.

| Column | Type | Meaning |
| --- | --- | --- |
| `opportunity_key` | varchar | Primary key. |
| `corridor_key` | varchar | Corridor. |
| `scenario` | varchar | Strategy scenario. |
| `opportunity_score` | double | Weighted sum of component percentiles, 0 to 100. |
| `scenario_rank` | bigint | Rank within the scenario. |
| `score_cost_level` | double | Percentile of cost level. |
| `score_persistence` | double | Percentile of persistence. |
| `score_customer_gap` | double | Percentile of the customer gap. |
| `score_low_competition` | double | Percentile of fewest providers. |
| `score_market_size` | double | Percentile of receiving-country inflows. |
| `cost_level_pct` | double | Median provider cost, four-quarter average. |
| `avg_total_cost_pct` | double | Service average, four quarters. |
| `best_three_cost_pct` | double | Best-three cost, four quarters. |
| `customer_gap_pts` | double | Median provider minus best three. |
| `provider_count` | double | Average providers observed. |
| `persistence_share` | double | Share of the last 12 observed quarters above the median corridor. |
| `fx_margin_pct` | double | Average FX margin, four quarters. |
| `receiving_inflow_usd_million` | double | Total remittances received by the country from everywhere. Not a corridor volume. |
| `service_observations` | hugeint | Service prices behind the score. |
| `fatf_status` | varchar | FATF listing on 30 October 2026. |
| `has_uk_sanctions_regime` | boolean | A UK country sanctions regime exists. |
| `compliance_route` | varchar | Whether compliance review comes before commercial work. |

## fct_data_quality

Grain: quarter and check.

| Column | Type | Meaning |
| --- | --- | --- |
| `quality_key` | varchar | Primary key. |
| `period_key` | varchar | Quarter. |
| `check_name` | varchar | Check. |
| `dimension` | varchar | Quality dimension. |
| `rows_flagged` | bigint | Rows failing. |
| `rows_tested` | bigint | Rows the check applies to. |
| `flagged_share` | double | rows_flagged / rows_tested. |

## rpt_published_reconciliation

Grain: one figure from a World Bank RPW report, rebuilt from source rows.

| Column | Type | Meaning |
| --- | --- | --- |
| `benchmark_id` | varchar | Primary key. |
| `report_issue` | integer | RPW report issue. |
| `period_key` | varchar | Quarter. |
| `amount_usd` | integer | 200 or 500. |
| `metric` | varchar | Type of figure. |
| `segment` | varchar | Segment. |
| `published_pct` | double | Published value. |
| `rebuilt_pct` | double | Value rebuilt here. |
| `service_count` | bigint | Services averaged. |
| `difference_pts` | double | Rebuilt minus published. |
| `status` | varchar | Matches when equal to two decimals, the precision published. |

## dim_date

Grain: observed quarter. 2011 Q2, 2011 Q4, 2012 Q2, 2012 Q4 and 2025 Q2 were never collected.

| Column | Type | Meaning |
| --- | --- | --- |
| `period_key` | varchar | Primary key, source format such as 2025_3Q. |
| `year` | integer | Year. |
| `quarter` | integer | Quarter number. |
| `period_label` | varchar | Display label. |
| `quarter_start` | date | First day of the quarter. |
| `period_index` | integer | 1 for the first observed quarter, without gaps. |
| `recency` | integer | 1 for the latest observed quarter. |
| `quarters_since_previous` | integer | Calendar quarters since the previous observation. |
| `is_headline_period` | boolean | Latest quarter in the source. |
| `has_payment_detail` | boolean | Payment instrument recorded (2016 Q2 onward). |

## dim_country

Grain: country. Used for both sending and receiving roles.

| Column | Type | Meaning |
| --- | --- | --- |
| `country_key` | varchar | Primary key, ISO alpha-3. |
| `country_name` | varchar | Name. |
| `region` | varchar | World Bank region, Q3 2025; high-income countries filled from the region_supplement seed. |
| `region_short` | varchar | Region for chart labels. |
| `income_group` | varchar | World Bank income group. |
| `is_g20` | boolean | G20 member. |
| `fatf_status` | varchar | FATF listing. |
| `has_uk_sanctions_regime` | boolean | UK country sanctions regime exists. |
| `inflow_usd_million` | double | Remittances received from all countries, latest year. |
| `inflow_year` | integer | Year of the inflow figure. |

## dim_corridor

Grain: sending and receiving country pair.

| Column | Type | Meaning |
| --- | --- | --- |
| `corridor_key` | varchar | Primary key, for example GBR-IND. |
| `sending_iso3` | varchar | Sending country. |
| `receiving_iso3` | varchar | Receiving country. |
| `corridor_name` | varchar | Display name. |
| `sending_country` | varchar | Name. |
| `receiving_country` | varchar | Name. |
| `sending_region` | varchar | Region. |
| `receiving_region` | varchar | Region. |
| `focus_market` | varchar | United Kingdom, Germany or Other. |
| `first_period` | varchar | First quarter observed. |
| `last_period` | varchar | Last quarter observed. |
| `observed_quarters` | bigint | Quarters observed. |
| `is_active` | boolean | Observed in the latest quarter. |

## dim_provider

Grain: provider identity.

| Column | Type | Meaning |
| --- | --- | --- |
| `provider_key` | varchar | Primary key. |
| `provider_name` | varchar | Display name. |
| `main_provider_type` | varchar | Most common type; label only. |
| `main_comparison_group` | varchar | Most common comparison group; label only. |
| `is_digital_only_mto` | boolean | In the World Bank's digital-only MTO index. |
| `first_period` | varchar | First quarter observed. |
| `last_period` | varchar | Last quarter observed. |
| `corridors_ever` | bigint | Corridors ever observed. |
| `corridors_latest` | bigint | Corridors in the latest quarter. |
| `sending_countries_latest` | bigint | Sending countries in the latest quarter. |

## dim_provider_type

Grain: provider type.

| Column | Type | Meaning |
| --- | --- | --- |
| `provider_type_key` | varchar | Primary key. |
| `provider_type` | varchar | Type as classified by the World Bank, spelling standardised. |
| `comparison_group` | varchar | Group used in charts. |

## dim_service

Grain: combination of payment method, channel, receiving method, speed and digital status.

| Column | Type | Meaning |
| --- | --- | --- |
| `service_key` | varchar | Primary key. |
| `payment_method` | varchar | How the sender pays. |
| `access_channel` | varchar | Where the transfer starts. |
| `receiving_method` | varchar | How the money is received. |
| `speed` | varchar | Stated speed. |
| `speed_order` | integer | Sort order. |
| `digital_status` | varchar | World Bank definition of a digital transfer. |

## dim_transfer_amount

Grain: surveyed amount.

| Column | Type | Meaning |
| --- | --- | --- |
| `amount_usd` | integer | Primary key. |
| `amount_label` | varchar | Display label. |
