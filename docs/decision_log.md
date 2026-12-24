# Decision log

| # | Decision | Why | Cost |
|---|---|---|---|
| 1 | Use the World Bank's simple average as the headline | It reproduces the published figures, so the base is checkable | Not weighted by money moved, which nobody publishes |
| 2 | Flag problem rows, never delete them | Every count ties to the source and each analysis shows its filter | Each query must choose its population |
| 3 | Treat a survey amount as comparable within 30% of nominal | Percentages on US$14 and US$200 are not the same thing. 25% was tried first, and dropped the UK and eurozone in 2022 for currency reasons alone | A judgement. The eleven corridors that rank consistently high are the same at both |
| 4 | Count each provider once per corridor, through its cheapest offer | A provider surveyed on 12 routes should not weigh 12 times one surveyed on 1 | Measures the best price, not the one most customers pay |
| 5 | Summarise a provider's gap to the market by its median corridor | One extreme corridor moved Wise's average from about -0.6 to -1.3 points and changed who ranked first | Says nothing about the size of rare extremes |
| 6 | Keep undistorted and distorted exchange rates apart | Official rates in Malawi, Nigeria or Myanmar can differ widely from market rates, giving false "negative cost" | 2 corridors leave the scoring |
| 7 | Cluster every interval and error by corridor | Prices within a corridor are not independent | Wider intervals |
| 8 | Split the shortlist into "room to undercut" and "cheap options already exist" | A wide gap can occur where cheaper options already exist, as from Italy to Serbia | One more column to explain |
| 9 | Do not use modelled bilateral flows as corridor size | They are estimates for one year | Market size is a country total only |
| 10 | Full rebuild instead of incremental loads | It takes seconds and picks up World Bank revisions | None at this size |
| 11 | Write the Power BI model and pages as text | Changes can be reviewed, and fields are tested against the model | Layout edits made in Desktop must be copied back to the build script |
| 12 | Keep row-level prices out of the repository | Single-quote reuse rights remain unconfirmed | Readers download 51 MB to rebuild |
| 13 | Leave out a separate experiment study | The data holds no experiment, and unrelated data would not support any conclusion here | None |
| 14 | Fix the backtest rules in a committed file before calculating any result | Otherwise a favourable outcome could be chosen afterwards | The result was unfavourable and stands |
| 15 | Keep the score's weights after cost alone beat it | Refitting to ten past years would hide the finding. The report shows both ranks | Readers see two rankings |
| 16 | Cluster regression errors by corridor and by provider | One bank quotes in many corridors. Corridor clusters alone gave intervals less than half as wide for the bank gap | Fewer clear results |
| 17 | Build a new release beside the old one and swap at the end | A failed check leaves the working version untouched | About 300 MB of space per kept release |
| 18 | Stop the written outputs until a person has read them against new data | A refreshed number inside an old sentence is worse than an old report | A manual step each quarter |
| 19 | No affordability index from national income | Average income per person does not describe the people who send or receive money | Only cost by income group is reported |
| 20 | Compare a pricing scenario with scored corridors only | The simulator first used the average of all 348 corridors. Inflation distorts many of those percentages, so the saving looked too large: US$7.77, now US$4.77, on US$200. With one corridor selected it uses that corridor | None |
| 21 | Recommend cost alone although customer affordability scored 83.2% against 82.5% | The lead is 0.7 points with an interval from −5.1 to +6.4. Cost alone was the benchmark set in advance, uses one observed price and needs no weights | A reader may ask why the top bar is not the choice, so every output explains it |
| 22 | Show provider price, coverage and stability as three aligned bar charts | The scatter chart they replace had overlapping names, and bubble size was hard to compare | More space |
| 23 | Use everyday country names, such as South Korea and DR Congo | Official long names were cut off in tables and charts | Names differ from the World Bank's file. The country codes do not |
| 24 | Print a separate executive report | A dashboard saved as PDF keeps filters and buttons that do nothing on paper | One more output to rebuild |
| 25 | Put Costa Rica to Nicaragua back into the backtest | It meets the protocol. A data check had read US dollars as a mislabelled currency. Found by a calculation that does not use the warehouse | Affordability's lead over cost alone fell from 1.2 to 0.7 points. The recommendation did not change |
| 26 | Describe the survey as prices, never as customer behaviour | It records quotes collected by researchers. Nobody's choice of provider was observed | "Customers pay" became "surveyed cost" |
| 27 | Give the range around provider positions | WorldRemit, Paysend and Wise overlap, so a strict order would claim too much | Less of a headline |
