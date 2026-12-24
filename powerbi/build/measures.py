"""DAX measures: (name, folder, format, description, expression).

Two rules keep every number honest whatever the user selects:
  * Snapshot measures use the LATEST quarter in the filter context, so several selected quarters
    are never averaged together. On a chart by quarter, each point is its own latest quarter.
  * With no transfer amount selected, US$200 is used, so US$200 and US$500 are never mixed.
"""

PCT, PTS, WHOLE, SHARE, USD, USD0 = (
    '0.00"%"',
    "+0.00;-0.00;0.00",
    "#,0",
    "0.0%",
    r"\U\S$#,0.00",
    r"\U\S$#,0",
)

LATEST = "VAR _period = MAX ( 'Period'[Period index] )"
AMOUNT = "VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )"


def snapshot(expression: str, *filters: str, headline: bool = True) -> str:
    parts = [expression, "'Period'[Period index] = _period", "'Amount'[Amount US$] = _amount"]
    if headline:
        parts.append("'Prices'[Is headline] = TRUE ()")
    return (
        f"{LATEST}\n{AMOUNT}\nRETURN\n\tCALCULATE (\n\t\t"
        + ",\n\t\t".join([*parts, *filters])
        + "\n\t)"
    )


def market(expression: str, *filters: str) -> str:
    return snapshot(expression, *filters, headline=False)


MEASURES = [
    # ---- Price level
    ("Average cost %", "1 Price level", PCT, "Simple average of total cost across services, the World Bank's published basis. Latest quarter in view.",
     snapshot("AVERAGE ( 'Prices'[Total cost %] )")),
    ("Median cost %", "1 Price level", PCT, "Half of services cost less than this.", snapshot("MEDIAN ( 'Prices'[Total cost %] )")),
    ("Like-for-like cost %", "1 Price level", PCT, "Average over services whose amount is really worth US$140 to US$260 today. Ignores the amount slicer.",
     f"{LATEST}\nRETURN\n\tCALCULATE (\n\t\tAVERAGE ( 'Prices'[Total cost %] ),\n\t\t'Period'[Period index] = _period,\n\t\tREMOVEFILTERS ( 'Amount' ),\n\t\t'Prices'[Is headline] = TRUE (),\n\t\t'Prices'[Is real US$200] = TRUE ()\n\t)"),
    ("Cheapest cost %", "1 Price level", PCT, "Lowest service cost.", snapshot("MIN ( 'Prices'[Total cost %] )")),
    ("Highest cost %", "1 Price level", PCT, "Highest service cost.", snapshot("MAX ( 'Prices'[Total cost %] )")),
    ("Lower quartile %", "1 Price level", PCT, "A quarter of services cost less than this.", snapshot("PERCENTILE.INC ( 'Prices'[Total cost %], 0.25 )")),
    ("Upper quartile %", "1 Price level", PCT, "A quarter of services cost more than this.", snapshot("PERCENTILE.INC ( 'Prices'[Total cost %], 0.75 )")),
    ("Price spread (pts)", "1 Price level", "0.00", "Interquartile range: the spread of the middle half of prices.", "[Upper quartile %] - [Lower quartile %]"),
    ("Cost per transfer US$", "1 Price level", USD, "Average cost in money terms on the nominal survey amount.",
     f"{AMOUNT}\nRETURN\n\t[Average cost %] / 100 * _amount"),
    ("SDG target %", "1 Price level", PCT, "UN Sustainable Development Goal 10.c: remittance cost below 3% by 2030.", "3"),
    ("Gap to 3% target (pts)", "1 Price level", PTS, "Average cost minus the 3% target.", "IF ( NOT ISBLANK ( [Average cost %] ), [Average cost %] - [SDG target %] )"),
    # ---- Fee and FX
    ("Average fee %", "2 Fee and FX margin", PCT, "Explicit fee as a share of the amount sent.", snapshot("AVERAGE ( 'Prices'[Fee %] )")),
    ("Average FX margin %", "2 Fee and FX margin", PCT, "Gap between the interbank rate and the customer's rate. Zero where no currency is converted.",
     snapshot("AVERAGE ( 'Prices'[FX margin %] )")),
    ("FX margin % where converted", "2 Fee and FX margin", PCT, "FX margin over services that convert currency.",
     snapshot("AVERAGE ( 'Prices'[FX margin %] )", "'Prices'[FX status] = \"Converted\"")),
    ("FX share of cost", "2 Fee and FX margin", SHARE, "Average FX margin divided by average total cost.", "DIVIDE ( [Average FX margin %], [Average cost %] )"),
    ("Fee share of cost", "2 Fee and FX margin", SHARE, "Average fee divided by average total cost.", "DIVIDE ( [Average fee %], [Average cost %] )"),
    ("Fee per transfer US$", "2 Fee and FX margin", USD, "Average fee on the nominal amount.", f"{AMOUNT}\nRETURN\n\t[Average fee %] / 100 * _amount"),
    ("FX cost per transfer US$", "2 Fee and FX margin", USD, "Average FX margin on the nominal amount.", f"{AMOUNT}\nRETURN\n\t[Average FX margin %] / 100 * _amount"),
    ("Low-fee, high-margin services", "2 Fee and FX margin", WHOLE, "Services with a fee of 1% or less and an FX margin above 2%.",
     snapshot("COUNTROWS ( 'Prices' )", "'Prices'[Fee %] <= 1", "'Prices'[FX margin %] > 2")),
    ("Low-fee services with a high margin", "2 Fee and FX margin", SHARE, "Of services with a fee of 1% or less, the share whose FX margin is above 2%.",
     "DIVIDE ( [Low-fee, high-margin services], " + "\n\t" + snapshot("COUNTROWS ( 'Prices' )", "'Prices'[Fee %] <= 1").replace("\n", "\n\t") + "\n)"),
    # ---- Change over time
    ("Change on previous quarter (pts)", "3 Change over time", PTS, "Against the previous observed quarter. 2025 Q2 was not collected.",
     f"{LATEST}\nVAR _before =\n\tCALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = _period - 1 )\nRETURN\n\tIF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )"),
    ("Change on a year earlier (pts)", "3 Change over time", PTS, "Against the same quarter one year before.",
     "VAR _start = MAX ( 'Period'[Quarter start] )\nVAR _before =\n\tCALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Quarter start] = EDATE ( _start, -12 ) )\nRETURN\n\tIF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )"),
    ("Change since 2011 (pts)", "3 Change over time", PTS, "Against 2011 Q1, the first quarter in the file.",
     "VAR _before =\n\tCALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )\nRETURN\n\tIF ( NOT ISBLANK ( _before ) && NOT ISBLANK ( [Average cost %] ), [Average cost %] - _before )"),
    ("Fee change since 2011 (pts)", "3 Change over time", PTS, "Change in the average fee since 2011 Q1.",
     "[Average fee %] - CALCULATE ( [Average fee %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )"),
    ("FX change since 2011 (pts)", "3 Change over time", PTS, "Change in the average FX margin since 2011 Q1.",
     "[Average FX margin %] - CALCULATE ( [Average FX margin %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 )"),
    ("Cost bridge (pts)", "3 Change over time", "0.00;-0.00;0.00", "Steps from the 2011 Q1 average to the average now.",
     "SWITCH (\n\tSELECTEDVALUE ( 'Cost bridge'[Step order] ),\n\t1, CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = 1 ),\n\t2, [Fee change since 2011 (pts)],\n\t3, [FX change since 2011 (pts)]\n)"),
    ("Cost, 4-quarter average %", "3 Change over time", PCT, "Average of the last four observed quarters.",
     f"{LATEST}\nRETURN\n\tAVERAGEX (\n\t\tFILTER ( ALL ( 'Period'[Period index] ), 'Period'[Period index] <= _period && 'Period'[Period index] > _period - 4 ),\n\t\tVAR _index = 'Period'[Period index]\n\t\tRETURN CALCULATE ( [Average cost %], REMOVEFILTERS ( 'Period' ), 'Period'[Period index] = _index )\n\t)"),
    # ---- Coverage
    ("Services priced", "4 Coverage", WHOLE, "Service prices behind the averages.", snapshot("COUNTROWS ( 'Prices' )")),
    ("Corridors", "4 Coverage", WHOLE, "Sending-receiving country pairs observed.", snapshot("DISTINCTCOUNT ( 'Prices'[Corridor key] )")),
    ("Sending countries", "4 Coverage", WHOLE, "Sending countries observed.", snapshot("DISTINCTCOUNT ( 'Prices'[Sending ISO3] )")),
    ("Receiving countries", "4 Coverage", WHOLE, "Receiving countries observed.", snapshot("DISTINCTCOUNT ( 'Prices'[Receiving ISO3] )")),
    ("Providers", "4 Coverage", WHOLE, "Provider identities observed. Coverage in the survey, not market share.", snapshot("DISTINCTCOUNT ( 'Prices'[Provider key] )")),
    # ---- Corridors
    ("Corridor average cost %", "5 Corridors", PCT, "Average of corridor averages: each corridor counts once.", market("AVERAGE ( 'Corridor Quarter'[Average cost %] )")),
    ("Corridor average fee %", "5 Corridors", PCT, "Average of corridor average fees: each corridor counts once.", market("AVERAGE ( 'Corridor Quarter'[Average fee %] )")),
    ("Corridor average FX margin %", "5 Corridors", PCT, "Average of corridor average FX margins: each corridor counts once.", market("AVERAGE ( 'Corridor Quarter'[Average FX margin %] )")),
    ("Providers observed", "5 Corridors", WHOLE, "Number of providers in the corridor. Over several corridors, the average, shown as a whole number.", market("AVERAGE ( 'Corridor Quarter'[Provider count] )")),
    ("Typical provider cost %", "5 Corridors", PCT, "Median provider's cheapest offer, averaged over corridors.", market("AVERAGE ( 'Corridor Quarter'[Median provider cost %] )")),
    ("Best three providers cost %", "5 Corridors", PCT, "Average of the three cheapest providers.", market("AVERAGE ( 'Corridor Quarter'[Best three cost %] )")),
    ("Potential saving (pts)", "5 Corridors", "0.00", "Typical provider minus best three. Not a realised saving.",
     market("AVERAGE ( 'Corridor Quarter'[Customer gap pts] )")),
    ("Potential saving US$", "5 Corridors", USD, "Potential saving on one transfer of the selected amount.", f"{AMOUNT}\nRETURN\n\t[Potential saving (pts)] / 100 * _amount"),
    ("Real value of amount US$", "5 Corridors", USD0, "What the surveyed local amount is worth today.", market("AVERAGE ( 'Corridor Quarter'[Real amount US$] )")),
    ("Corridors with under 4 providers", "5 Corridors", WHOLE, "Corridors where fewer than four providers were observed.",
     market("COUNTROWS ( 'Corridor Quarter' )", "'Corridor Quarter'[Provider count] < 4")),
    ("Comparable corridor cost %", "5 Corridors", PCT, "Corridor average, blank where the surveyed amount has drifted, under 4 providers are observed, or the official exchange rate is distorted. Used for rankings.",
     market("AVERAGE ( 'Corridor Quarter'[Average cost %] )", "'Corridor Quarter'[Is rankable] = TRUE ()")),
    ("Corridor cost rank", "5 Corridors", WHOLE, "1 is the most expensive comparable corridor in the current selection.",
     "IF (\n\tHASONEVALUE ( 'Corridor'[Corridor] ) && NOT ISBLANK ( [Comparable corridor cost %] ),\n\tRANKX ( ALLSELECTED ( 'Corridor' ), [Comparable corridor cost %],, DESC, DENSE )\n)"),
    ("Cheapness order", "5 Corridors", "0.00", "Sort helper: highest for the cheapest comparable corridor, blank when not comparable.",
     "IF ( NOT ISBLANK ( [Comparable corridor cost %] ), 1000 - [Comparable corridor cost %] )"),
    # ---- Providers
    ("Markets observed", "6 Providers", WHOLE, "Corridors where the provider was observed.", market("COUNTROWS ( 'Provider Market' )")),
    ("Provider cost %", "6 Providers", PCT, "Provider's cheapest offer, averaged over its corridors. Depends on where it operates: compare with premium instead.",
     market("AVERAGE ( 'Provider Market'[Best cost %] )")),
    ("Premium to median (pts)", "6 Providers", PTS, "Provider's cheapest offer minus the median provider in the same corridor, for its middle corridor. Negative means cheaper. A median, so one distorted corridor cannot decide it.",
     market("MEDIAN ( 'Provider Market'[Premium to median pts] )")),
    ("Cheapest in market", "6 Providers", "0%", "Share of the provider's corridors where it is cheapest.",
     "DIVIDE ( " + market("COUNTROWS ( 'Provider Market' )", "'Provider Market'[Is cheapest] = TRUE ()").replace("\n", "\n\t") + ",\n\t[Markets observed]\n) + 0"),
    ("Top three in market", "6 Providers", "0%", "Share of the provider's corridors where it ranks in the top three.",
     "DIVIDE ( " + market("COUNTROWS ( 'Provider Market' )", "'Provider Market'[Is top three] = TRUE ()").replace("\n", "\n\t") + ",\n\t[Markets observed]\n) + 0"),
    ("Average rank on fee", "6 Providers", "0.0", "Average rank when providers are compared on fee alone.", market("AVERAGE ( 'Provider Market'[Rank on fee] )")),
    ("Average rank on total cost", "6 Providers", "0.0", "Average rank on total cost.", market("AVERAGE ( 'Provider Market'[Rank on total] )")),
    ("Places lost after FX", "6 Providers", PTS.replace("0.00", "0.0"), "Average rank on total cost minus average rank on fee. Positive: looks cheaper than it is.",
     market("AVERAGE ( 'Provider Market'[Places lost after FX] )")),
    ("Price volatility (pts)", "6 Providers", "0.00", "Standard deviation of the provider's price in a corridor over its last 8 observations, for its middle corridor.",
     market("MEDIAN ( 'Provider Market'[Rolling volatility pts] )")),
    ("Enough markets", "6 Providers", "0", "1 when the provider has at least the chosen minimum number of corridors. Used as a visual filter.",
     "INT ( [Markets observed] >= SELECTEDVALUE ( 'Minimum markets'[Minimum markets], 20 ) )"),
    ("Provider rank", "6 Providers", WHOLE, "Rank by premium to median among providers with enough markets.",
     "IF (\n\tHASONEVALUE ( 'Provider'[Provider] ) && [Enough markets] = 1,\n\tRANKX (\n\t\tFILTER ( ALLSELECTED ( 'Provider' ), [Enough markets] = 1 ),\n\t\t[Premium to median (pts)],, ASC\n\t)\n)"),
    ("Markets where the lowest fee misleads", "6 Providers", SHARE, "Share of corridors where the provider with the lowest fee is not the cheapest overall.",
     f"{LATEST}\n{AMOUNT}\nVAR _markets =\n\tCALCULATETABLE (\n\t\tADDCOLUMNS (\n\t\t\tVALUES ( 'Provider Market'[Corridor key] ),\n\t\t\t\"@win\", CALCULATE ( COUNTROWS ( 'Provider Market' ), 'Provider Market'[Rank on fee] = 1, 'Provider Market'[Rank on total] = 1 ),\n\t\t\t\"@providers\", CALCULATE ( COUNTROWS ( 'Provider Market' ) )\n\t\t),\n\t\t'Period'[Period index] = _period,\n\t\t'Amount'[Amount US$] = _amount\n\t)\nVAR _eligible = FILTER ( _markets, [@providers] >= 4 )\nRETURN\n\tDIVIDE ( COUNTROWS ( FILTER ( _eligible, ISBLANK ( [@win] ) ) ), COUNTROWS ( _eligible ) )"),
    # ---- Opportunity
    ("Opportunity score", "7 Opportunities", "0.0", "Weighted score from 0 to 100 under the selected strategy. Weights are hypothetical.",
     "VAR _scenario = SELECTEDVALUE ( 'Strategy'[Strategy], \"Evidence-led\" )\nRETURN\n\tCALCULATE ( AVERAGE ( 'Opportunity'[Score] ), 'Strategy'[Strategy] = _scenario )"),
    ("Opportunity rank", "7 Opportunities", WHOLE, "Rank under the selected strategy.",
     "VAR _scenario = SELECTEDVALUE ( 'Strategy'[Strategy], \"Evidence-led\" )\nRETURN\n\tCALCULATE ( MIN ( 'Opportunity'[Rank] ), 'Strategy'[Strategy] = _scenario )"),
    ("Holds under random weights", "7 Opportunities", "0%", "Share of 5,000 random weightings that put the corridor in the top 20.", "AVERAGE ( 'Opportunity'[Random weight top 20 share] )"),
    ("Cost part of score", "7 Opportunities", "0", "Percentile of cost level.", "AVERAGE ( 'Opportunity'[Score cost] )"),
    ("Persistence part of score", "7 Opportunities", "0", "Percentile of persistence.", "AVERAGE ( 'Opportunity'[Score persistence] )"),
    ("Saving part of score", "7 Opportunities", "0", "Percentile of the customer gap.", "AVERAGE ( 'Opportunity'[Score saving] )"),
    ("Competition part of score", "7 Opportunities", "0", "Percentile of fewest providers.", "AVERAGE ( 'Opportunity'[Score competition] )"),
    ("Market size part of score", "7 Opportunities", "0", "Percentile of money received by the country from everywhere.", "AVERAGE ( 'Opportunity'[Score market size] )"),
    ("Opportunity cost level %", "7 Opportunities", PCT, "Typical provider cost, four-quarter average.", "AVERAGE ( 'Opportunity'[Cost level %] )"),
    ("Opportunity best three %", "7 Opportunities", PCT, "Best three providers, four-quarter average.", "AVERAGE ( 'Opportunity'[Best three cost %] )"),
    ("Rank on cost alone", "7 Opportunities", WHOLE, "Rank when only the typical cost counts. In the backtest this simple rule did better than the full score.", "MIN ( 'Opportunity'[Cost rank] )"),
    # ---- Evidence
    ("Still open a year later", "8 Evidence", "0%", "Share of picked corridors that were still among the most expensive quarter, with an above-median gap to the three cheapest providers, four surveys later.",
     "DIVIDE ( SUM ( 'Backtest'[Corridors still open] ), SUM ( 'Backtest'[Corridors measured] ) )"),
    ("Corridors checked", "8 Evidence", WHOLE, "Picked corridors that could be measured four surveys later.", "SUM ( 'Backtest'[Corridors measured] )"),
    ("Change since 2016 Q2 (pts)", "8 Evidence", PTS, "Change in cost since 2016 Q2. Needs one basis; blank when both are mixed.",
     "IF ( HASONEVALUE ( 'Same Service'[Basis] ), AVERAGE ( 'Same Service'[Change pts] ) )"),
    ("Gap in 2017 (pts)", "8 Evidence", PTS, "Price against the median provider in 2017, middle matched corridor.", "IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Gap before] ) )"),
    ("Gap now (pts)", "8 Evidence", PTS, "Price against the median provider in the latest four surveys, same corridors.", "IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Gap now] ) )"),
    ("Own price change (pts)", "8 Evidence", PTS, "Change in the provider's own price between the two periods.", "IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Price change] ) )"),
    ("Market price change (pts)", "8 Evidence", PTS, "Change in the median provider's price between the two periods.", "IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), AVERAGE ( 'Provider Shift'[Market change] ) )"),
    ("Matched corridors", "8 Evidence", WHOLE, "Corridors where the provider was surveyed in both periods.", "IF ( HASONEVALUE ( 'Provider Shift'[Provider name] ), SUM ( 'Provider Shift'[Matched corridors count] ) )"),
    # ---- Scenario
    ("Scenario price per transfer US$", "9 Scenario (assumptions)", USD, "Fee plus FX margin charged to the customer. ILLUSTRATIVE.",
     "VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )\nRETURN\n\t[Fee US$ value] + _amount * [FX margin % value] / 100"),
    ("Scenario price %", "9 Scenario (assumptions)", PCT, "Scenario price as a share of the amount. ILLUSTRATIVE.",
     "DIVIDE ( [Scenario price per transfer US$], SELECTEDVALUE ( 'Amount'[Amount US$], 200 ) ) * 100"),
    ("Scenario variable cost US$", "9 Scenario (assumptions)", USD, "Processing cost plus variable cost. ILLUSTRATIVE.",
     "[Processing cost US$ value] + SELECTEDVALUE ( 'Amount'[Amount US$], 200 ) * [Variable cost % value] / 100"),
    ("Contribution per transfer US$", "9 Scenario (assumptions)", USD, "Price minus variable cost. ILLUSTRATIVE; not any company's profit.",
     "[Scenario price per transfer US$] - [Scenario variable cost US$]"),
    ("Monthly contribution US$", "9 Scenario (assumptions)", USD0, "Contribution times monthly transfers. ILLUSTRATIVE.", "[Contribution per transfer US$] * [Monthly transfers value]"),
    ("Operating contribution US$", "9 Scenario (assumptions)", USD0, "Monthly contribution minus fixed cost. ILLUSTRATIVE.", "[Monthly contribution US$] - [Fixed cost US$ value]"),
    ("Break-even transfers", "9 Scenario (assumptions)", WHOLE, "Monthly transfers needed to cover fixed cost. Blank when a transfer earns nothing above its variable cost. ILLUSTRATIVE.",
     "IF ( ROUND ( [Contribution per transfer US$], 6 ) > 0, ROUNDUP ( ROUND ( DIVIDE ( [Fixed cost US$ value], [Contribution per transfer US$] ), 6 ), 0 ) )"),
    ("Scored corridors", "7 Opportunities", WHOLE, "Corridors that passed the eligibility checks and were scored.", "DISTINCTCOUNT ( 'Opportunity'[Corridor key] )"),
    ("Benchmark price %", "9 Scenario (assumptions)", PCT, "OBSERVED. The typical (median) provider's cost over the last four surveys, averaged over the scored corridors in the selection. With one corridor selected it is that corridor's own typical cost, the figure shown in the ranking. Corridors that failed the eligibility checks are left out, because an amount eroded by inflation makes their percentages misleading.",
     "VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )\nVAR _last = CALCULATE ( MAX ( 'Period'[Period index] ), REMOVEFILTERS ( 'Period' ) )\nRETURN\n\tAVERAGEX (\n\t\tVALUES ( 'Opportunity'[Corridor key] ),\n\t\tVAR _corridor = 'Opportunity'[Corridor key]\n\t\tRETURN\n\t\t\tCALCULATE (\n\t\t\t\tAVERAGE ( 'Corridor Quarter'[Median provider cost %] ),\n\t\t\t\tREMOVEFILTERS ( 'Period' ),\n\t\t\t\t'Period'[Period index] > _last - 4,\n\t\t\t\t'Amount'[Amount US$] = _amount,\n\t\t\t\t'Corridor'[Corridor key] = _corridor\n\t\t\t)\n\t)"),
    ("Benchmark price US$", "9 Scenario (assumptions)", USD, "OBSERVED. The benchmark price on the selected amount.", "[Benchmark price %] / 100 * SELECTEDVALUE ( 'Amount'[Amount US$], 200 )"),
    ("Scenario saving per transfer US$", "9 Scenario (assumptions)", USD, "Benchmark price minus scenario price. Positive: the scenario is cheaper for the customer. ILLUSTRATIVE, because the scenario price is assumed.",
     "IF ( NOT ISBLANK ( [Benchmark price US$] ), [Benchmark price US$] - [Scenario price per transfer US$] )"),
    ("Contribution by volume US$", "9 Scenario (assumptions)", USD0, "Operating contribution at each volume on the axis. ILLUSTRATIVE.",
     "VAR _volume = SELECTEDVALUE ( 'Volume axis'[Transfers] )\nRETURN\n\tIF ( NOT ISBLANK ( _volume ), _volume * [Contribution per transfer US$] - [Fixed cost US$ value] )"),
    # ---- Quality
    ("Rows flagged", "10 Data quality", WHOLE, "Rows failing the check in the selected quarters.", "SUM ( 'Quality Check'[Rows flagged count] )"),
    ("Rows tested", "10 Data quality", WHOLE, "Rows the check applies to.", "SUM ( 'Quality Check'[Rows tested count] )"),
    ("Share flagged", "10 Data quality", "0.00%", "Rows flagged divided by rows tested.", "DIVIDE ( [Rows flagged], [Rows tested] )"),
    ("Published figures matched", "10 Data quality", WHOLE, "World Bank figures reproduced to two decimals.", "CALCULATE ( COUNTROWS ( 'Published Check' ), 'Published Check'[Status] = \"Matches\" )"),
    ("Published figures tested", "10 Data quality", WHOLE, "World Bank figures compared.", "COUNTROWS ( 'Published Check' )"),
    # ---- Titles
    ("Title: period", "Titles", None, "Reporting period and coverage line.",
     f"{LATEST}\nVAR _label = CALCULATE ( MAX ( 'Period'[Quarter] ), 'Period'[Period index] = _period )\nVAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )\nVAR _corridors = [Corridors]\nVAR _places =\n\tIF (\n\t\t_corridors = 1,\n\t\t\"1 corridor, \",\n\t\tFORMAT ( _corridors, \"#,0\" ) & \" corridors, \" & FORMAT ( [Sending countries], \"#,0\" ) & \" sending and \" & FORMAT ( [Receiving countries], \"#,0\" ) & \" receiving countries, \"\n\t)\nRETURN\n\t\"Prices observed in \" & _label & \" for sending US$\" & _amount & \"  |  \" & _places & FORMAT ( [Providers], \"#,0\" ) & IF ( [Providers] = 1, \" provider, \", \" providers, \" ) & FORMAT ( [Services priced], \"#,0\" ) & IF ( [Services priced] = 1, \" service\", \" services\" )"),
    ("Title: headline", "Titles", None, "One-sentence reading of the current selection.",
     "IF (\n\tISBLANK ( [Average cost %] ),\n\t\"No prices match this selection. Clear a filter to continue.\",\n\t\"Surveyed services cost \" & FORMAT ( [Average cost %], \"0.00\" ) & \"% on average and \" & FORMAT ( [Median cost %], \"0.00\" ) & \"% at the median. The exchange rate accounts for \" & FORMAT ( [FX share of cost], \"0%\" ) & \" of it.\"\n)"),
    ("Title: corridors", "Titles", None, "UK and Germany against other senders, from the current selection.",
     "VAR _uk = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = \"United Kingdom\" )\nVAR _germany = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = \"Germany\" )\nVAR _other = CALCULATE ( [Corridor average cost %], 'Corridor'[Focus market] = \"Other\" )\nRETURN\n\tIF (\n\t\tISBLANK ( _uk ) || ISBLANK ( _germany ) || ISBLANK ( _other ),\n\t\t\"Corridors in the selection cost \" & FORMAT ( [Corridor average cost %], \"0.0\" ) & \"% on average.\",\n\t\t\"Corridors from the United Kingdom average \" & FORMAT ( _uk, \"0.0\" ) & \"% and from Germany \" & FORMAT ( _germany, \"0.0\" ) & \"%, against \" & FORMAT ( _other, \"0.0\" ) & \"% from other sending countries.\"\n\t)"),
    ("Title: providers", "Titles", None, "The three providers furthest below the median, from the current selection.",
     "VAR _enough = FILTER ( ALLSELECTED ( 'Provider'[Provider] ), [Enough markets] = 1 )\nVAR _three = TOPN ( 3, _enough, [Premium to median (pts)], ASC )\nRETURN\n\tIF (\n\t\tCOUNTROWS ( _enough ) < 3,\n\t\t\"Too few providers meet the minimum number of corridors. Lower the minimum to continue.\",\n\t\t\"Furthest below the median provider in the corridors they serve: \" & CONCATENATEX ( _three, 'Provider'[Provider], \", \", [Premium to median (pts)], ASC ) & \".\"\n\t)"),
    ("Title: true cost", "Titles", None, "Fee and margin in money terms, from the current selection.",
     "VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )\nRETURN\n\tIF (\n\t\tISBLANK ( [Average cost %] ),\n\t\t\"No prices match this selection. Clear a filter to continue.\",\n\t\t\"Sending US$\" & _amount & \" cost US$\" & FORMAT ( [Cost per transfer US$], \"0.00\" ) & \" on average: US$\" & FORMAT ( [Fee per transfer US$], \"0.00\" ) & \" in fees and US$\" & FORMAT ( [FX cost per transfer US$], \"0.00\" ) & \" in the exchange rate.\"\n\t)"),
    ("Title: opportunities", "Titles", None, "The first-ranked corridor under the selected strategy.",
     "VAR _first = TOPN ( 1, FILTER ( VALUES ( 'Corridor'[Corridor] ), NOT ISBLANK ( [Opportunity rank] ) ), [Opportunity rank], ASC )\nVAR _name = MAXX ( _first, 'Corridor'[Corridor] )\nRETURN\n\tIF (\n\t\tISBLANK ( _name ),\n\t\t\"No scored corridor matches this selection. Clear a filter to continue.\",\n\t\t_name & \" is ranked \" & FORMAT ( MAXX ( _first, [Opportunity rank] ), \"0\" ) & \" of \" & FORMAT ( CALCULATE ( [Scored corridors], REMOVEFILTERS () ), \"0\" ) & \" under \" & SELECTEDVALUE ( 'Strategy'[Strategy], \"Evidence-led\" ) & \" weights, and stays in the top 20 under \" & FORMAT ( MAXX ( _first, [Holds under random weights] ), \"0%\" ) & \" of random weightings.\"\n\t)"),
    ("Title: benchmark", "Titles", None, "Which observed price the scenario is compared with.",
     "VAR _amount = SELECTEDVALUE ( 'Amount'[Amount US$], 200 )\nVAR _value = FORMAT ( [Benchmark price %], \"0.00\" ) & \"% of US$\" & _amount & \" ≈ US$\" & FORMAT ( [Benchmark price US$], \"0.00\" )\nRETURN\n\tSWITCH (\n\t\tTRUE (),\n\t\tISBLANK ( [Benchmark price %] ), \"No scored corridor matches this selection, so there is no benchmark.\",\n\t\t[Scored corridors] = 1, \"Benchmark: the typical provider from \" & MAXX ( 'Opportunity', RELATED ( 'Corridor'[Corridor] ) ) & \", average of the last four surveys. \" & _value & \".\",\n\t\t\"Benchmark: the typical provider, averaged over \" & FORMAT ( [Scored corridors], \"0\" ) & \" scored corridors and four surveys. \" & _value & \".\"\n\t)"),
    ("Title: corridor", "Titles", None, "Corridor drill-through heading.", "SELECTEDVALUE ( 'Corridor'[Corridor], \"All corridors in selection\" )"),
    ("Title: provider", "Titles", None, "Provider drill-through heading.", "SELECTEDVALUE ( 'Provider'[Provider], \"All providers in selection\" )"),
    ("Title: scenario", "Titles", None, "Plain reading of the scenario.",
     "IF (\n\tROUND ( [Contribution per transfer US$], 6 ) <= 0,\n\t\"At this price a transfer earns nothing above its variable cost, so there is no break-even volume.\",\n\t\"At \" & FORMAT ( [Scenario price %], \"0.00\" ) & \"% per transfer, \" & FORMAT ( [Break-even transfers], \"#,0\" ) & \" transfers a month would cover the assumed costs.\"\n)"),
]  # fmt: skip
