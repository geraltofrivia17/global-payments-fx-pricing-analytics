# DAX measure catalogue

109 explicit measures. Generated from `powerbi/build/measures.py`.

Snapshot measures use the latest quarter in the selection and default to US$200, so quarters and amounts are never mixed.

## 1 Price level

**Average cost %**: Simple average of total cost across services, the World Bank's published basis. Latest quarter in view.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Prices'[Total cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Median cost %**: Half of services cost less than this.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        MEDIAN ( 'Prices'[Total cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Like-for-like cost %**: Average over services whose amount is really worth US$140 to US$260 today. Ignores the amount slicer.

```dax
VAR _period = MAX ( 'Period'[Period index] )
RETURN
    CALCULATE (
        AVERAGE ( 'Prices'[Total cost %] ),
        'Period'[Period index] = _period,
        REMOVEFILTERS ( 'Amount' ),
        'Prices'[Is headline] = TRUE (),
        'Prices'[Is real US$200] = TRUE ()
    )
```

**Cheapest cost %**: Lowest service cost.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        MIN ( 'Prices'[Total cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Highest cost %**: Highest service cost.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        MAX ( 'Prices'[Total cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Lower quartile %**: A quarter of services cost less than this.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        PERCENTILE.INC ( 'Prices'[Total cost %], 0.25 ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Upper quartile %**: A quarter of services cost more than this.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        PERCENTILE.INC ( 'Prices'[Total cost %], 0.75 ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Price spread (pts)**: Interquartile range: the spread of the middle half of prices.

```dax
[Upper quartile %] - [Lower quartile %]
```

**Cost per transfer US$**: Average cost in money terms on the nominal survey amount.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    [Average cost %] / 100 * _amount
```

**SDG target %**: UN Sustainable Development Goal 10.c: remittance cost below 3% by 2030.

```dax
3
```

**Gap to 3% target (pts)**: Average cost minus the 3% target.

```dax
IF ( NOT ISBLANK ( [Average cost %] ), [Average cost %] - [SDG target %] )
```

## 2 Fee and FX margin

**Average fee %**: Explicit fee as a share of the amount sent.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Prices'[Fee %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Average FX margin %**: Gap between the interbank rate and the customer's rate. Zero where no currency is converted.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Prices'[FX margin %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**FX margin % where converted**: FX margin over services that convert currency.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Prices'[FX margin %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE (),
        'Prices'[FX status] = "Converted"
    )
```

**FX share of cost**: Average FX margin divided by average total cost.

```dax
DIVIDE ( [Average FX margin %], [Average cost %] )
```

**Fee share of cost**: Average fee divided by average total cost.

```dax
DIVIDE ( [Average fee %], [Average cost %] )
```

**Fee per transfer US$**: Average fee on the nominal amount.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    [Average fee %] / 100 * _amount
```

**FX cost per transfer US$**: Average FX margin on the nominal amount.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    [Average FX margin %] / 100 * _amount
```

**Low-fee, high-margin services**: Services with a fee of 1% or less and an FX margin above 2%.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        COUNTROWS ( 'Prices' ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE (),
        'Prices'[Fee %] <= 1,
        'Prices'[FX margin %] > 2
    )
```

**Low-fee services with a high margin**: Of services with a fee of 1% or less, the share whose FX margin is above 2%.

```dax
DIVIDE ( [Low-fee, high-margin services], 
    VAR _period = MAX ( 'Period'[Period index] )
    VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
    RETURN
        CALCULATE (
            COUNTROWS ( 'Prices' ),
            'Period'[Period index] = _period,
            'Amount'[Amount US$] = _amount,
            'Prices'[Is headline] = TRUE (),
            'Prices'[Fee %] <= 1
        )
)
```

## 3 Change over time

**Change on previous quarter (pts)**: Against the previous observed quarter. 2025 Q2 was not collected.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _before =
    CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = _period - 1 )
RETURN
    IF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )
```

**Change on a year earlier (pts)**: Against the same quarter one year before.

```dax
VAR _start = MAX ( 'Period'[Quarter start] )
VAR _before =
    CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Quarter start] = EDATE ( _start, -12 ) )
RETURN
    IF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )
```

**Change since 2011 (pts)**: Against 2011 Q1, the first quarter in the file.

```dax
VAR _before =
    CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )
RETURN
    IF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )
```

**Fee change since 2011 (pts)**: Change in the average fee since 2011 Q1.

```dax
[Average fee %] - CALCULATE ( [Average fee %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )
```

**FX change since 2011 (pts)**: Change in the average FX margin since 2011 Q1.

```dax
[Average FX margin %] - CALCULATE ( [Average FX margin %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )
```

**Cost bridge (pts)**: Steps from the 2011 Q1 average to the average now.

```dax
SWITCH (
    SELECTEDVALUE ( 'Cost bridge'[Step order] ),
    1, CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 ),
    2, [Fee change since 2011 (pts)],
    3, [FX change since 2011 (pts)]
)
```

**Cost, 4-quarter average %**: Average of the last four observed quarters.

```dax
VAR _period = MAX ( 'Period'[Period index] )
RETURN
    AVERAGEX (
        FILTER ( ALL ( 'Period'[Period index] ), 'Period'[Period index] <= _period && 'Period'[Period index] > _period - 4 ),
        VAR _index = 'Period'[Period index]
        RETURN CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = _index )
    )
```

## 4 Coverage

**Services priced**: Service prices behind the averages.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        COUNTROWS ( 'Prices' ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Corridors**: Sending-receiving country pairs observed.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( 'Prices'[Corridor key] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Sending countries**: Sending countries observed.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( 'Prices'[Sending ISO3] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Receiving countries**: Receiving countries observed.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( 'Prices'[Receiving ISO3] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

**Providers**: Provider identities observed. Coverage in the survey, not market share.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( 'Prices'[Provider key] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Prices'[Is headline] = TRUE ()
    )
```

## 5 Corridors

**Corridor average cost %**: Average of corridor averages: each corridor counts once.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Average cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Corridor average fee %**: Average of corridor average fees: each corridor counts once.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Average fee %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Corridor average FX margin %**: Average of corridor average FX margins: each corridor counts once.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Average FX margin %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Providers observed**: Number of providers in the corridor. Over several corridors, the average, shown as a whole number.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Provider count] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Typical provider cost %**: Median provider's cheapest offer, averaged over corridors.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Median provider cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Best three providers cost %**: Average of the three cheapest providers.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Best three cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Potential saving (pts)**: Typical provider minus best three. Not a realised saving.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Customer gap pts] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Potential saving US$**: Potential saving on one transfer of the selected amount.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    [Potential saving (pts)] / 100 * _amount
```

**Real value of amount US$**: What the surveyed local amount is worth today.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Real amount US$] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Corridors with under 4 providers**: Corridors where fewer than four providers were observed.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        COUNTROWS ( 'Corridor Quarter' ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Corridor Quarter'[Provider count] < 4
    )
```

**Comparable corridor cost %**: Corridor average, blank where the surveyed amount has drifted, under 4 providers are observed, or the official exchange rate is distorted. Used for rankings.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Corridor Quarter'[Average cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount,
        'Corridor Quarter'[Is rankable] = TRUE ()
    )
```

**Corridor cost rank**: 1 is the most expensive comparable corridor in the current selection.

```dax
IF (
    HASONEVALUE ( 'Corridor'[Corridor] ) && NOT ISBLANK ( [Comparable corridor cost %] ),
    RANKX ( ALLSELECTED ( 'Corridor' ), [Comparable corridor cost %],, DESC, DENSE )
)
```

**Cheapness order**: Sort helper: highest for the cheapest comparable corridor, blank when not comparable.

```dax
IF ( NOT ISBLANK ( [Comparable corridor cost %] ), 1000 - [Comparable corridor cost %] )
```

## 6 Providers

**Markets observed**: Corridors where the provider was observed.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        COUNTROWS ( 'Provider Market' ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Provider cost %**: Provider's cheapest offer, averaged over its corridors. Depends on where it operates: compare with premium instead.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Provider Market'[Best cost %] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Premium to median (pts)**: Provider's cheapest offer minus the median provider in the same corridor, for its middle corridor. Negative means cheaper. A median, so one distorted corridor cannot decide it.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        MEDIAN ( 'Provider Market'[Premium to median pts] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Cheapest in market**: Share of the provider's corridors where it is cheapest.

```dax
DIVIDE ( VAR _period = MAX ( 'Period'[Period index] )
    VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
    RETURN
        CALCULATE (
            COUNTROWS ( 'Provider Market' ),
            'Period'[Period index] = _period,
            'Amount'[Amount US$] = _amount,
            'Provider Market'[Is cheapest] = TRUE ()
        ),
    [Markets observed]
) + 0
```

**Top three in market**: Share of the provider's corridors where it ranks in the top three.

```dax
DIVIDE ( VAR _period = MAX ( 'Period'[Period index] )
    VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
    RETURN
        CALCULATE (
            COUNTROWS ( 'Provider Market' ),
            'Period'[Period index] = _period,
            'Amount'[Amount US$] = _amount,
            'Provider Market'[Is top three] = TRUE ()
        ),
    [Markets observed]
) + 0
```

**Average rank on fee**: Average rank when providers are compared on fee alone.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Provider Market'[Rank on fee] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Average rank on total cost**: Average rank on total cost.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Provider Market'[Rank on total] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Places lost after FX**: Average rank on total cost minus average rank on fee. Positive: looks cheaper than it is.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        AVERAGE ( 'Provider Market'[Places lost after FX] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Price volatility (pts)**: Standard deviation of the provider's price in a corridor over its last 8 observations, for its middle corridor.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    CALCULATE (
        MEDIAN ( 'Provider Market'[Rolling volatility pts] ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
```

**Enough markets**: 1 when the provider has at least the chosen minimum number of corridors. Used as a visual filter.

```dax
INT ( [Markets observed] >= SELECTEDVALUE ( 'Minimum markets'[Minimum markets], 20 ) )
```

**Provider rank**: Rank by premium to median among providers with enough markets.

```dax
IF (
    HASONEVALUE ( 'Provider'[Provider] ) && [Enough markets] = 1,
    RANKX (
        FILTER ( ALLSELECTED ( 'Provider' ), [Enough markets] = 1 ),
        [Premium to median (pts)],, ASC
    )
)
```

**Markets where the lowest fee misleads**: Share of corridors where the provider with the lowest fee is not the cheapest overall.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
VAR _markets =
    CALCULATETABLE (
        ADDCOLUMNS (
            VALUES ( 'Provider Market'[Corridor key] ),
            "@win", CALCULATE ( COUNTROWS ( 'Provider Market' ), 'Provider Market'[Rank on fee] = 1, 'Provider Market'[Rank on total] = 1 ),
            "@providers", CALCULATE ( COUNTROWS ( 'Provider Market' ) )
        ),
        'Period'[Period index] = _period,
        'Amount'[Amount US$] = _amount
    )
VAR _eligible = FILTER ( _markets, [@providers] >= 4 )
RETURN
    DIVIDE ( COUNTROWS ( FILTER ( _eligible, ISBLANK ( [@win] ) ) ), COUNTROWS ( _eligible ) )
```

## 7 Opportunities

**Opportunity score**: Weighted score from 0 to 100 under the selected strategy. Weights are hypothetical.

```dax
VAR _scenario = SELECTEDVALUE ( 'Strategy'[Strategy], "Evidence-led" )
RETURN
    CALCULATE ( AVERAGE ( 'Opportunity'[Score] ), 'Strategy'[Strategy] = _scenario )
```

**Opportunity rank**: Rank under the selected strategy.

```dax
VAR _scenario = SELECTEDVALUE ( 'Strategy'[Strategy], "Evidence-led" )
RETURN
    CALCULATE ( MIN ( 'Opportunity'[Rank] ), 'Strategy'[Strategy] = _scenario )
```

**Holds under random weights**: Share of 5,000 random weightings that put the corridor in the top 20.

```dax
AVERAGE ( 'Opportunity'[Random weight top 20 share] )
```

**Cost part of score**: Percentile of cost level.

```dax
AVERAGE ( 'Opportunity'[Score cost] )
```

**Persistence part of score**: Percentile of persistence.

```dax
AVERAGE ( 'Opportunity'[Score persistence] )
```

**Saving part of score**: Percentile of the customer gap.

```dax
AVERAGE ( 'Opportunity'[Score saving] )
```

**Competition part of score**: Percentile of fewest providers.

```dax
AVERAGE ( 'Opportunity'[Score competition] )
```

**Market size part of score**: Percentile of money received by the country from everywhere.

```dax
AVERAGE ( 'Opportunity'[Score market size] )
```

**Opportunity cost level %**: Typical provider cost, four-quarter average.

```dax
AVERAGE ( 'Opportunity'[Cost level %] )
```

**Opportunity best three %**: Best three providers, four-quarter average.

```dax
AVERAGE ( 'Opportunity'[Best three cost %] )
```

**Rank on cost alone**: Rank when only the typical cost counts. In the backtest this simple rule did better than the full score.

```dax
MIN ( 'Opportunity'[Cost rank] )
```

**Scored corridors**: Corridors that passed the eligibility checks and were scored.

```dax
DISTINCTCOUNT ( 'Opportunity'[Corridor key] )
```

## 8 Evidence

**Still open a year later**: Share of picked corridors that were still among the most expensive quarter, with an above-median gap to the three cheapest providers, four surveys later.

```dax
DIVIDE ( SUM ( 'Backtest'[Corridors still open] ), SUM ( 'Backtest'[Corridors measured] ) )
```

**Corridors checked**: Picked corridors that could be measured four surveys later.

```dax
SUM ( 'Backtest'[Corridors measured] )
```

**Change since 2016 Q2 (pts)**: Change in cost since 2016 Q2. Needs one basis; blank when both are mixed.

```dax
IF ( HASONEVALUE ( 'Same Service'[Basis] ), AVERAGE ( 'Same Service'[Change pts] ) )
```

**Gap in 2017 (pts)**: Price against the median provider in 2017, middle matched corridor.

```dax
IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Gap before] ) )
```

**Gap now (pts)**: Price against the median provider in the latest four surveys, same corridors.

```dax
IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Gap now] ) )
```

**Own price change (pts)**: Change in the provider's own price between the two periods.

```dax
IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Price change] ) )
```

**Market price change (pts)**: Change in the median provider's price between the two periods.

```dax
IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Market change] ) )
```

**Matched corridors**: Corridors where the provider was surveyed in both periods.

```dax
IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), SUM ( 'Provider Shift'[Matched corridors count] ) )
```

## 9 Scenario (assumptions)

**Scenario price per transfer US$**: Fee plus FX margin charged to the customer. ILLUSTRATIVE.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    [Fee US$ value] + _amount * [FX margin % value] / 100
```

**Scenario price %**: Scenario price as a share of the amount. ILLUSTRATIVE.

```dax
DIVIDE ( [Scenario price per transfer US$], SELECTEDVALUE ( 'Amount'[Amount US$], 200 ) ) * 100
```

**Scenario variable cost US$**: Processing cost plus variable cost. ILLUSTRATIVE.

```dax
[Processing cost US$ value] + SELECTEDVALUE ( 'Amount'[Amount US$], 200 ) * [Variable cost % value] / 100
```

**Contribution per transfer US$**: Price minus variable cost. ILLUSTRATIVE; not any company's profit.

```dax
[Scenario price per transfer US$] - [Scenario variable cost US$]
```

**Monthly contribution US$**: Contribution times monthly transfers. ILLUSTRATIVE.

```dax
[Contribution per transfer US$] * [Monthly transfers value]
```

**Operating contribution US$**: Monthly contribution minus fixed cost. ILLUSTRATIVE.

```dax
[Monthly contribution US$] - [Fixed cost US$ value]
```

**Break-even transfers**: Monthly transfers needed to cover fixed cost. Blank when a transfer earns nothing above its variable cost. ILLUSTRATIVE.

```dax
IF ( ROUND ( [Contribution per transfer US$], 6 ) > 0, ROUNDUP ( ROUND ( DIVIDE ( [Fixed cost US$ value], [Contribution per transfer US$] ), 6 ), 0 ) )
```

**Benchmark price %**: OBSERVED. The typical (median) provider's cost over the last four surveys, averaged over the scored corridors in the selection. With one corridor selected it is that corridor's own typical cost, the figure shown in the ranking. Corridors that failed the eligibility checks are left out, because an amount eroded by inflation makes their percentages misleading.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
VAR _last = CALCULATE ( MAX ( 'Period'[Period index] ), REMOVEFILTERS ( 'Period' ) )
RETURN
    AVERAGEX (
        VALUES ( 'Opportunity'[Corridor key] ),
        VAR _corridor = 'Opportunity'[Corridor key]
        RETURN
            CALCULATE (
                AVERAGE ( 'Corridor Quarter'[Median provider cost %] ),
                REMOVEFILTERS ( 'Period' ),
                'Period'[Period index] > _last - 4,
                'Amount'[Amount US$] = _amount,
                'Corridor'[Corridor key] = _corridor
            )
    )
```

**Benchmark price US$**: OBSERVED. The benchmark price on the selected amount.

```dax
[Benchmark price %] / 100 * SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
```

**Scenario saving per transfer US$**: Benchmark price minus scenario price. Positive: the scenario is cheaper for the customer. ILLUSTRATIVE, because the scenario price is assumed.

```dax
IF ( NOT ISBLANK ( [Benchmark price US$] ), [Benchmark price US$] - [Scenario price per transfer US$] )
```

**Contribution by volume US$**: Operating contribution at each volume on the axis. ILLUSTRATIVE.

```dax
VAR _volume = SELECTEDVALUE ( 'Volume axis'[Transfers] )
RETURN
    IF ( NOT ISBLANK ( _volume ), _volume * [Contribution per transfer US$] - [Fixed cost US$ value] )
```

## 10 Data quality

**Rows flagged**: Rows failing the check in the selected quarters.

```dax
SUM ( 'Quality Check'[Rows flagged count] )
```

**Rows tested**: Rows the check applies to.

```dax
SUM ( 'Quality Check'[Rows tested count] )
```

**Share flagged**: Rows flagged divided by rows tested.

```dax
DIVIDE ( [Rows flagged], [Rows tested] )
```

**Published figures matched**: World Bank figures reproduced to two decimals.

```dax
CALCULATE ( COUNTROWS ( 'Published Check' ), 'Published Check'[Status] = "Matches" )
```

**Published figures tested**: World Bank figures compared.

```dax
COUNTROWS ( 'Published Check' )
```

## Titles

**Title: period**: Reporting period and coverage line.

```dax
VAR _period = MAX ( 'Period'[Period index] )
VAR _label = CALCULATE ( MAX ( 'Period'[Quarter] ), 'Period'[Period index] = _period )
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
VAR _corridors = [Corridors]
VAR _places =
    IF (
        _corridors = 1,
        "1 corridor, ",
        FORMAT ( _corridors, "#,0" ) & " corridors, " & FORMAT ( [Sending countries], "#,0" ) & " sending and " & FORMAT ( [Receiving countries], "#,0" ) & " receiving countries, "
    )
RETURN
    "Prices observed in " & _label & " for sending US$" & _amount & "  |  " & _places & FORMAT ( [Providers], "#,0" ) & IF ( [Providers] = 1, " provider, ", " providers, " ) & FORMAT ( [Services priced], "#,0" ) & IF ( [Services priced] = 1, " service", " services" )
```

**Title: headline**: One-sentence reading of the current selection.

```dax
IF (
    ISBLANK ( [Average cost %] ),
    "No prices match this selection. Clear a filter to continue.",
    "Surveyed services cost " & FORMAT ( [Average cost %], "0.00" ) & "% on average and " & FORMAT ( [Median cost %], "0.00" ) & "% at the median. The exchange rate accounts for " & FORMAT ( [FX share of cost], "0%" ) & " of it."
)
```

**Title: corridors**: UK and Germany against other senders, from the current selection.

```dax
VAR _uk = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = "United Kingdom" )
VAR _germany = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = "Germany" )
VAR _other = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = "Other" )
RETURN
    IF (
        ISBLANK ( _uk ) || ISBLANK ( _germany ) || ISBLANK ( _other ),
        "Corridors in the selection cost " & FORMAT ( [Corridor average cost %], "0.0" ) & "% on average.",
        "Corridors from the United Kingdom average " & FORMAT ( _uk, "0.0" ) & "% and from Germany " & FORMAT ( _germany, "0.0" ) & "%, against " & FORMAT ( _other, "0.0" ) & "% from other sending countries."
    )
```

**Title: providers**: The three providers furthest below the median, from the current selection.

```dax
VAR _enough = FILTER ( ALLSELECTED ( 'Provider'[Provider] ), [Enough markets] = 1 )
VAR _three = TOPN ( 3, _enough, [Premium to median (pts)], ASC )
RETURN
    IF (
        COUNTROWS ( _enough ) < 3,
        "Too few providers meet the minimum number of corridors. Lower the minimum to continue.",
        "Furthest below the median provider in the corridors they serve: " & CONCATENATEX ( _three, 'Provider'[Provider], ", ", [Premium to median (pts)], ASC ) & "."
    )
```

**Title: true cost**: Fee and margin in money terms, from the current selection.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
RETURN
    IF (
        ISBLANK ( [Average cost %] ),
        "No prices match this selection. Clear a filter to continue.",
        "Sending US$" & _amount & " cost US$" & FORMAT ( [Cost per transfer US$], "0.00" ) & " on average: US$" & FORMAT ( [Fee per transfer US$], "0.00" ) & " in fees and US$" & FORMAT ( [FX cost per transfer US$], "0.00" ) & " in the exchange rate."
    )
```

**Title: opportunities**: The first-ranked corridor under the selected strategy.

```dax
VAR _first = TOPN ( 1, FILTER ( VALUES ( 'Corridor'[Corridor] ), NOT ISBLANK ( [Opportunity rank] ) ), [Opportunity rank], ASC )
VAR _name = MAXX ( _first, 'Corridor'[Corridor] )
RETURN
    IF (
        ISBLANK ( _name ),
        "No scored corridor matches this selection. Clear a filter to continue.",
        _name & " is ranked " & FORMAT ( MAXX ( _first, [Opportunity rank] ), "0" ) & " of " & FORMAT ( CALCULATE ( [Scored corridors], REMOVEFILTERS () ), "0" ) & " under " & SELECTEDVALUE ( 'Strategy'[Strategy], "Evidence-led" ) & " weights, and stays in the top 20 under " & FORMAT ( MAXX ( _first, [Holds under random weights] ), "0%" ) & " of random weightings."
    )
```

**Title: benchmark**: Which observed price the scenario is compared with.

```dax
VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )
VAR _value = FORMAT ( [Benchmark price %], "0.00" ) & "% of US$" & _amount & " ≈ US$" & FORMAT ( [Benchmark price US$], "0.00" )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( [Benchmark price %] ), "No scored corridor matches this selection, so there is no benchmark.",
        [Scored corridors] = 1, "Benchmark: the typical provider from " & MAXX ( 'Opportunity', RELATED ( 'Corridor'[Corridor] ) ) & ", average of the last four surveys. " & _value & ".",
        "Benchmark: the typical provider, averaged over " & FORMAT ( [Scored corridors], "0" ) & " scored corridors and four surveys. " & _value & "."
    )
```

**Title: corridor**: Corridor drill-through heading.

```dax
SELECTEDVALUE ( 'Corridor'[Corridor], "All corridors in selection" )
```

**Title: provider**: Provider drill-through heading.

```dax
SELECTEDVALUE ( 'Provider'[Provider], "All providers in selection" )
```

**Title: scenario**: Plain reading of the scenario.

```dax
IF (
    ROUND ( [Contribution per transfer US$], 6 ) <= 0,
    "At this price a transfer earns nothing above its variable cost, so there is no break-even volume.",
    "At " & FORMAT ( [Scenario price %], "0.00" ) & "% per transfer, " & FORMAT ( [Break-even transfers], "#,0" ) & " transfers a month would cover the assumed costs."
)
```
