# Known limitations

**What the data cannot answer**

- How much money moves in a corridor, who the customers are, or any provider's share, cost or profit.
- Whether a lower price would bring more transfers.
- Prices after 2025 Q3. On 24 December 2026 the World Bank site still published the file used here, and `payments-pricing refresh` found nothing newer.

**What could change a conclusion**

- **The comparable-amount band.** Sub-Saharan Africa's like-for-like average runs from 6.0% to 7.8% depending on it. The published figure is 8.5%.
- **UK and euro amounts.** GBP 120 and EUR 140 were worth about US$158 in 2025, so fixed fees weigh a little more than on a true US$200.
- **Distorted exchange rates.** Margins below −5% are caught. Smaller distortions, and ones that make a corridor look expensive, are not. Treat United Arab Emirates to Sudan (22% margin) and Spain to Bolivia (11%) with care.
- **Survey coverage.** "Few providers" means few were surveyed. Others may operate.
- **Provider type.** The World Bank's classification is used as recorded. It lists Walmart2World under banks, for example.
- **Payment and receiving details** exist only from 2016 Q2.

- **The opportunity score is not the best predictor.** On ten past years, ranking on cost alone found more lasting price gaps (82% against 74%). The extra factors are business preferences. See [backtest](backtest.md).
- **The backtest uses today's copy of the survey.** Corrections made later are already in it, so past rankings are point-in-time by date, not by release.
- **Whether more providers mean lower prices is not settled.** The link is clear between corridors and weak within them. See [regression](regression.md).
- **The banks' widening gap may be partly a recording change.** A jump in Italian banks' prices explains some of it. See [provider history](provider_history.md).

**Open items**

- Looking for a new release on the World Bank site has been tested against a simulated site, not yet with a real new release.
- Two of 52 published figures are not reproduced: sending to Indonesia in 2025 Q1, where the report may have missed the United States, and the Western Union and MoneyGram index, whose exact rule is unknown. Neither is used in a finding. See [reconciliation](reconciliation.md#the-two-figures-that-differ).
- Whether the company that collects the survey keeps rights in single provider quotes. Rows are left out until that is answered. See [data licensing](data_licensing.md).
- The jurisdiction screen is a snapshot (FATF, 30 October 2026; UK sanctions regimes, March 2026). "Standard" means only that a receiving country was on neither list. It is not a legal opinion, and sending countries were not screened.

**Questions the data supports only in part**

| Question | What is missing |
|---|---|
| How has competition changed? | The survey changed its own coverage, so provider counts mix entry with sampling |
| How do advertised fees differ from total cost? | Fees are quotes, not adverts. The lowest fee stands in for what an advert would show |
| Where should a provider enter? | A shortlist to investigate. Entry needs demand, licences, partners and cost |
