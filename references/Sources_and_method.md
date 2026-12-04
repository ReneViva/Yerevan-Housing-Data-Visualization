# Sources and method

The full source list, with publishers, links and access dates, is in
**data/sources.csv** and in the report's reference list.

## Data

- **data/rentals.csv**: 276 cleaned asking rents from WSE.AM, downloaded on
  5 November 2026. Two rooms, 45–75 m², furniture advertised, priced in AMD. Each
  row has the road distance and empty-road driving time to Republic Square and
  back (OSRM, OpenStreetMap). The original 949-record extraction and screening
  evidence are in **_archive/previous-version**. Public access is not a
  redistribution licence.
- **data/tariffs.csv**: official electricity, gas, water and bus-fare facts.
- **data/wages.csv**: Armstat's average gross monthly wage; 2025 is used to value
  time.
- **data/taxi_tariffs.csv**: Yandex Go's official Yerevan rates for seven classes,
  24 November 2026. The report uses Comfort, and Start for comparison.
- **data/traffic_score_weekday.csv**: Yandex's 0–10 weekday traffic score,
  07:00–22:00, read at 15-minute steps from a Yandex chart for February 2020.
- **data/traffic_benchmarks.csv**: published traffic facts (Yandex, the Yerevan
  mayor, Numbeo).

Raw pages and how each taxi and traffic number was made are in
**data/raw/taxi_traffic_2026-11-24/README.md**.

## Method in short

- Districts are compared with Kentron, with Republic Square as the shared
  destination.
- **Direct monthly cost** = rent + winter bills (heating counted once, as gas)
  + transport. **Cost including time** adds commuting hours × a value of time.
- **Bus:** 12 km/h on the road route + 15 minutes per trip; the cheaper of single
  tickets or a 30-day pass.
- **Road traffic (car and taxi):** time = empty-road time ×
  (1 + 0.13 × (Yandex score − 2)). Trips leave at 08:45 (score 5.9) and 18:30
  (score 7.8). Yandex does not publish how its score turns into minutes. The 0.13
  gives about +75% at the evening peak, which matches the mayor's "70–80% longer
  at rush hour" (October 2026). Numbeo users' car commutes (about 27 km/h against
  42 km/h on empty roads) give the same stretch.
- **Car:** traffic time + 5 minutes parking per trip; 60 AMD/km plus 10,000 AMD
  parking a month.
- **Taxi:** Yandex fare per trip = minimum price (covers 1 km and 2.5 min) +
  price per km + price per minute, × surge, rounded up to the next 100 AMD. These
  rules are from Yandex's fare page; the rates are maximums and exclude surge.
  Waiting 3 minutes for the car counts as time, not money.
- Each district budget combines the district's median rent and median route.
  It is an example, not a real household bill.
- No p-values: the ads are one agency's catalogue, not a random sample, and the
  scenarios are not independent households.

## Why these charts

| Figure | Question | Chart | Reason |
|---|---|---|---|
| 1 | Where is rent cheaper? | Boxplots, sparse districts in a lighter colour | Show medians, spread and overlap of the ads, and which districts have fewer than 10 ads |
| 2 | How long is the commute? | Grouped bars | Compare bus, car and taxi in each district |
| 3 | What does a month cost? | Stacked bars, one panel per mode | Show rent, bills and transport adding up |
| 4 | How much saving is left? | Grouped bars for the closest case | Show rent saved, extra costs and what remains |
| 5 | When would the saving disappear? | Dot plot | Compare break-even values of time with the wage |
| 6 | When can the answer change? | Heatmap | Compare a heavy winter across values of time |
| 7 (Appendix) | How does traffic change the trip? | Line chart by hour | Shows the Yandex traffic curve turned into minutes |
| 8 (Appendix) | Start or Comfort, with surge? | Small multiples of lines | Show when, if ever, the taxi saving reaches zero |

Figures 7 and 8 support the method and the H4 discussion, so they sit in the
Appendix to keep the body near the instructor's 8-page guideline.

## Literature review sources

Checked on 4 December 2026 by a research agent; each entry records how far it
was verified.

- Alonso (1964), Mills (1967), Muth (1969): monocentric city / bid-rent model.
  Confirmed from library catalogues only; the report uses them only for the
  general idea of the rent–commuting trade-off.
- Center for Neighborhood Technology (2025), H+T Affordability Index: about
  page read (45% housing + transport benchmark; US tool).
- Mattingly and Morrissey (2014), *Cities* 38: 69–83: abstract read (housing +
  transport affordability in Auckland gives a different pattern).
- Small (2012), *Economics of Transportation* 1(1): 2–14: author preprint read
  (commuting time typically valued at about half the gross wage).
- U.S. DOT (2016) travel-time guidance: read from an archived copy (50% of
  hourly household income for local personal travel, range 35–60%).
- Asian Development Bank (2019), Armenia National Urban Assessment: read
  (radial road network, central traffic load, limited metro).
- World Bank (2024), HOME project information document: read (low vacancy,
  refugee housing pressure). No official study of Yerevan rents by district
  was found.

All charts use ggplot2 techniques from the DS116 lectures.

## Course requirements

The instructor's Guidelines for Reports (received 4 December 2026) are
summarised in `CLAUDE.md` section 2. The original course audit is in
**_archive/previous-version/references/course-requirements.md**. The rubric,
deadline, citation style and the instructor's AI policy still need
confirmation before submission. AI assistance is recorded in **references/AI_assistance.md**.
