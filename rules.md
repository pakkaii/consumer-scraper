# Prediction rule (Phase 7)

**Status:** approved by the owner on 20 Nov 2026, with the second score, before any held-out financial data was loaded.

**Order of work:**

1. Once this file is approved, it is committed together with the code and data it relies on (`src/tone_signal/backtest.py`, `data/signal.csv`, `data/financials/revenue.csv`).
2. That commit is tagged `phase7-prereg` and pushed to GitHub, which gives it a timestamp outside this computer.
3. Only after the push is any financial data for the held-out quarters loaded: no revenue, guidance or share prices before then.
4. The held-out revenue goes into `data/financials/revenue_holdout.csv` and is committed separately.

`uv run python -m tone_signal.backtest --holdout` refuses to score unless:

- the tag exists, and the copy of it on GitHub points to the same commit;
- rules.md, `src/tone_signal/backtest.py`, `data/signal.csv` and `data/financials/revenue.csv` are all part of the tagged commit and unchanged since then;
- `data/signal.csv` is unchanged since the Phase 6 commit named below;
- the held-out revenue file was first committed after the tag, has not been changed by any later commit and has no uncommitted edits (its first committed version is the one that counts);
- the three thresholds it recomputes from the training quarters equal the ones in the rule block;
- the predictions it works out equal the ones written below.

## In one sentence

For each of the eight held-out quarters, FY2022 Q1 to FY2023 Q4 (April 2021 to March 2023), the rule predicts one of two things. If the quarter's review-tone signal is above −0.09735, it predicts that Logitech's revenue grew more than 9.056% on the same quarter a year earlier. Otherwise it predicts that revenue did not grow that much.

The threshold is negative because tone drifted down through the training years, so a typical quarter sounded slightly gloomier than its own previous year. "Above" therefore means "less gloomy than usual".

## The rule

```rule
signal_threshold = -0.09735
growth_threshold = 0.0905624073
two_year_growth_threshold = 0.2213155365
holdout_first = FY2022Q1
holdout_last = FY2023Q4
signal_commit = 141a825
```

- **Signal:** the `signal` column of `data/signal.csv` as built in Phase 6 (commit 141a825). It is the quarter's mean review tone minus the mean of the previous four quarters' means. The values stored there, at four decimals, are binding. Approving this rule also settles ASSUMPTIONS.md A2f: every scored review counts equally, as in Phase 6, including the 1.7% that Jev was least sure of.
- **Prediction:** "above" if the signal is greater than `signal_threshold`, otherwise "not above".
- **Actual result:** "above" if year-over-year revenue growth is greater than `growth_threshold`, otherwise "not above". A value exactly equal to a threshold counts as "not above". Growth is not rounded before comparing.
- **Hit:** the prediction matches the actual result. All eight quarters are scored and reported, misses included. None is dropped, and nothing is re-fitted after the held-out results are loaded.
- **Where the numbers come from:** `signal_threshold` and `growth_threshold` are the medians (middle values) over the 24 training quarters, FY2016 Q1 to FY2021 Q4. `two_year_growth_threshold` belongs to the second score (below) and is the median over its 20 training quarters. All three are worked out by `uv run python -m tone_signal.backtest`. The numbers in the block above are binding as written. The code recomputes them and refuses to score if they differ.

### The eight predictions, fixed before any held-out financial data is loaded

These follow from the rule and the signal values already in `data/signal.csv`. The signal values are review data, not financial results.

```predictions
FY2022Q1  0.3067 above
FY2022Q2 -0.0410 above
FY2022Q3 -0.0478 above
FY2022Q4 -0.0401 above
FY2023Q1 -0.2640 not above
FY2023Q2 -0.3477 not above
FY2023Q3  0.0503 above
FY2023Q4  0.0347 above
```

Five of the eight are **close calls**: FY2022 Q2, Q3 and Q4, and FY2023 Q3 and Q4. In each, the signal is within two standard errors of the threshold, so sampling noise alone could flip the prediction. In training, 14 of the 24 were close calls. Most of the held-out score therefore rests on predictions that a different sample of reviews could reverse.

### Second score: two-year growth (added before approval at the owner's request)

**Why it was added.** Before approving, the owner pointed out that the pandemic distorts year-over-year growth. FY2021 boomed, so the four FY2022 quarters are compared with an unusually strong quarter a year earlier. Comparing with two years earlier is a common way to reduce that effect. That is the stated reason. It cannot be checked, because both the owner and Claude roughly knew how FY2022–FY2023 turned out when the score was added, so its likely result could be estimated. That is why the second score can never decide the result. Claude tried it on the training quarters only before it was added (see the table under "Why this rule").

- **What is scored:** the same eight predictions as above, unchanged. No new prediction is made.
- **Actual result:** "above" if two-year growth is greater than `two_year_growth_threshold` (+22.13%, about +10.5% a year), otherwise "not above". Ties and rounding are handled as in the main score.
- **Two-year growth:** this quarter's net sales divided by net sales in the same quarter two years earlier, minus one.
  - **This quarter's figure:** the same one the main score uses, from the quarter's original filings.
  - **The two-years-earlier figure, FY2022 quarters:** the FY2020 figure in `data/financials/revenue.csv`, which comes from the 10-K quarterly tables and is fixed by the pre-registration. FY2020 was mostly before the pandemic (its Q4, January to March 2020, takes in the start).
  - **The two-years-earlier figure, FY2023 quarters:** the FY2021 figure printed as the year-earlier column of the matching FY2022 quarter's filings, which the main score loads anyway (Q4 by the same subtraction). FY2021 was the boom year, so the fix is only partial for FY2023. This keeps both scores on figures printed in filings. All four FY2021 figures in `revenue.csv` come from earnings releases (the FY2021 10-K has no quarterly table, and the Q4 figure is the preliminary release figure). They are a cross-check only: any difference is reported, with whether it would change that quarter's result.
- **Threshold:** the median over the 20 training quarters that have revenue two years earlier, FY2017 Q1 to FY2021 Q4 (revenue starts in FY2015). The signal threshold stays −0.09735, so the predictions do not change.
- **Training record:** 8 of 20, against 16 of 19 for "same as last quarter". Close calls: 11 of 20.
- **How it is reported:** with the same figures as the main score: the shuffle test, the no-information yardstick (with k counted as held-out quarters whose two-year growth is above +22.13%) and the same comparisons. It is reported beside the main score, never instead of it.
- **The verdict rests on the main score alone,** whether the second score passes or fails. **The main score is the pre-registered test.** The report opens with a verdict line taken from the main score only. If only the second score is below the 5% line, the report says so and states that it does not count as a pass: two scores give luck two chances.
- **Its own weaknesses:**
  - Neighbouring quarters share a year of revenue, so the training results are far from independent and "same as last quarter" looks stronger than it is.
  - Eight training quarters (FY2019 Q1 to FY2020 Q4) compare a year under the new revenue standard (ASC 606, from FY2019) with one before it. The known effect on FY2019 two-year growth is up to about 1.6 points (FY2019 Q3). Removing it moves FY2019 Q2 and Q4 further above the line and leaves the training record at 8 of 20. The effect on the FY2020 quarters was never reported, so it is unknown. FY2020 Q1 (+21.56%, just below +22.13%) is the nearest of those quarters to the line.

### Sample

- **32 quarters have a signal,** FY2016 Q1 to FY2023 Q4: 24 for training and 8 held out.
- **FY2015 has no signal:** the first signal needs four earlier quarters.
- **FY2024 is left out:** the review dataset thins out and stops in September 2023 (ASSUMPTIONS.md A2c and A4).
- **Older reviews can't be used:** reviews from before April 2014 could in principle add training quarters (ASSUMPTIONS.md A10). But Quartr's earliest Logitech filing with quarterly revenue is the FY2016 annual report, which goes back only to FY2015, so growth for those quarters cannot be measured from it.

## How the actual result is measured

- **Revenue:** total net sales, as printed in Logitech's original filings, read through the Quartr connector.
  - **Q1 to Q3:** the quarter's original 10-Q (quarterly report).
  - **Q4:** the fiscal year's original 10-K (annual report) full-year figure minus the nine-month figure in that year's Q3 10-Q.
  - Amendments (10-Q/A, 10-K/A) and later reprints are ignored.
- **Year-earlier figure:** the comparative column of the same filings.
  - **Q1 to Q3:** the prior-year three-month column of the quarter's 10-Q.
  - **Q4:** the 10-K's prior-year full-year column minus the Q3 10-Q's prior-year nine-month column.
  - A later restatement therefore cannot change the answer. A FY2022 quarter's figure may differ between its own row and the FY2023 row that uses it as the year-earlier figure. Both are used as printed, and any difference is reported.
- **Growth:** this quarter's net sales divided by the year-earlier figure, minus one. There is no adjustment for quarter length (Logitech's quarters differ by a few days from year to year), extra weeks, currency or acquisitions. This matches how the training quarters were measured.
- **Cross-checks, never used for scoring:**
  - The earnings release's three-month figures go in their own columns of `revenue_holdout.csv`, and any difference from the filings is reported.
  - Any difference from the year-earlier figures already stored in `data/financials/revenue.csv` is also reported.
  - Quartr's own standardized revenue figures are a cross-check only.
- **If a filing is not in Quartr:** the run stops, and the quarter is reported as "not obtainable from Quartr". The same filing document (not SEC's machine-readable XBRL figures) would then be read from SEC EDGAR, only with the owner's go-ahead (ASSUMPTIONS.md A5). An earnings release or Quartr's standardized figure is never substituted.
- **File layout:** `data/financials/revenue_holdout.csv` has one row per held-out quarter, with the year-earlier figure in its own column and the Quartr document IDs used.

## Why this rule

The project's starting idea is that when customers sound happier than they did over the past year, sales are growing faster than usual. This rule is that idea in its simplest form. Both numbers are training medians worked out by code, not chosen by hand.

**The training quarters do not support it.** On the 24 training quarters this rule gets 10 right (see `docs/phase7_training.md`), which is no better than a coin. These other versions were tried, all on training quarters only:

| Version tried | Training record | Best no-information guess |
|---|---|---|
| This rule (signal above its median → growth above its median) | 10 of 24 | 12 of 24 |
| Signal above zero → revenue grew at all | 7 of 24 | 22 of 24, by always saying "grew" |
| Signal rose since last quarter → growth rose since last quarter | 10 of 23 | 13 of 23, by always saying "rose" |
| The same, using the mean star rating instead of tone | 11 of 23 | 13 of 23, by always saying "rose" |
| This rule's signal → two-year growth above its median (the second score) | 8 of 20 | 10 of 20 |
| Two-year change in tone (this quarter's mean tone minus the same quarter two years earlier) → two-year growth above its median | 8 of 20 | 10 of 20 |

The last version is not used. Mean tone drifts down by about 0.25 every two years, and Amazon's automatic review titles stop in FY2019 Q2 to Q3, in the middle of the two-year comparison for 9 of the 20 training quarters. It may therefore measure changes in the dataset rather than in customers.

Tone and growth even tend to move in opposite directions.

- **Correlation:** −0.05 with the raw numbers and −0.32 when only their order is compared (a "rank correlation"). The two differ because the huge pandemic growth figures dominate the raw version.
- **Year-on-year comparison:** comparing each quarter's mean tone with the same quarter a year earlier gives −0.51 (rank −0.71).
- **Where it shows most:** tone fell hardest when sales boomed, in April–December 2020 (FY2021 Q1–Q3) and in the record 2017 holiday quarter (FY2018 Q3). January–March 2021 went the other way, with a signal of +0.262 and growth of +116.6%.

The opposite rule (signal below its median → growth above its median) would have scored 14 of 24. Choosing it because it scored better on these same quarters would be fitting to noise, since a coin does at least that well 27% of the time. It would also mean picking the direction after seeing the answers, which is what a held-out test exists to prevent. So it is not proposed.

The test therefore asks whether the starting idea works on quarters it has not seen.

## How the result will be judged

- **The split is lopsided:** the rule says "above" for six of the eight quarters, so its score depends heavily on how many held-out quarters actually grew faster than 9.056%. Call that number k.
- **The no-information yardstick:** with no information, a rule with this 6-to-2 split scores 2 + k/2 on average. That runs from 2 (if k = 0) to 6 (if k = 8).
- **The pre-registered test:** keep the rule's eight predictions fixed, deal the eight actual results to the quarters at random, and ask how often that does at least as well as the rule did. If that happens less than 5% of the time (1 time in 20), the result counts as unlikely to be luck. Coin-flip odds are also reported, but they are not the test, because they ignore the lopsided split.
- **Comparisons reported beside the result (not scored):**
  - **Same as last quarter:** predict that this quarter lands on the same side of 9.056% as the previous one. That figure is public before the quarter being predicted ends, so a review signal is only useful if it beats it. Training record: 20 of 23.
  - **Always "above"** (scores k) and **always "not above"** (scores 8 − k).

## What eight quarters can and cannot show

- **Almost no result can count as evidence.** Work through every possible k with the shuffle test above and only one outcome passes the 5% line: exactly six quarters above 9.056% and all eight predictions right (luck alone does that 3.6% of the time). Every other outcome fails whatever the score, because with this split a high score can come from a lucky count of "above" quarters as easily as from the signal. A balanced 4-to-4 split would not help much: only 8 of 8 would pass there too. Eight quarters are simply too few for this kind of test to prove that a signal works. Its real job is to stop anyone reading meaning into a lucky score.
- **Even a pass would be narrow.** It would cover one company over one unusual stretch: the two years after the pandemic boom, with thresholds set mostly before it. It would not show that the rule works for other companies, other years or other marketplaces.
- **A poor score cannot prove that tone is useless.** Eight quarters are too few to tell a weak signal from none. A rule that is right 65% of the time still gets 4 or fewer of 8 right 29% of the time, and one that is right 75% of the time does so 11% of the time.
- **The second score has the same limits.** It uses the same six-to-two split of predictions, so the only outcome that could reach the 5% line is exactly six quarters with two-year growth above +22.13% and all eight predictions right. Even then it would not count as a pass.
- **The eight results are not independent.** Growth in neighbouring quarters tends to be alike: "same as last quarter" was right 20 of 23 times in training. So the eight results carry less information than eight separate tries would, and any odds quoted flatter the result.

## Unscored charts drawn beside the signal

Neither chart affects the hit count. Both are drawn only after the held-out revenue is scored.

**Guidance change at each earnings release.** This compares Logitech's outlook for the fiscal year with the outlook in the previous earnings release.

- **Measure compared:** constant-currency sales growth if both releases give it, otherwise US-dollar sales, otherwise non-GAAP operating income. If the two releases use different measures, the change is "not comparable".
- **Raised, held or lowered:** decided by the middle of the range. A narrowed range is judged by its new middle, "at least X" counts as X, and wording is ranked in order ("high single digits" is above "mid single digits"). "Held" means the middle is unchanged at the precision given.
- **New:** the first outlook for a fiscal year, usually in the previous year's Q4 release. A Q4 release is charted only as "new" for the next fiscal year.
- **None:** no outlook given, or the outlook withdrawn. The next outlook after "none" is "new".
- **Sources:** only earnings releases count. Quartr holds them from FY2018 Q1 on, so the chart starts there.

**Share-price move at each earnings release.** This is LOGI's simple return on Nasdaq in US dollars, using adjusted closing prices, minus the S&P 500's simple return (`^GSPC`, a price index) over the same two closes.

- **Time of the news:** the time on the release itself if it gives one. Otherwise, Quartr's event time (normally the start of the earnings call, which comes after the release), converted to New York time. The table records which source was used.
- **Before 9:30 a.m. or during trading hours:** from the previous trading day's close to that day's close.
- **At or after 4:00 p.m.:** from that day's close to the next trading day's close.
- **Days and closes:** trading days are those on which the price source has a LOGI closing price. On a scheduled early-close day, the close is 1:00 p.m.
- **Release date line:** if the release is dated before the start of the window, the table says so.
- **Coverage:** release dates are known from FY2018 Q1 on.
- **Price source:** the Yahoo Finance chart endpoint named in `config.toml`. Prices are downloaded only with the owner's go-ahead.

## Known weaknesses, stated before the test

- **The proposer knows roughly what happened.** Claude proposed this rule already knowing, from general knowledge, roughly how Logitech's revenue moved in FY2022 and FY2023, and already knowing the eight held-out signal values. So Claude could estimate in advance how this rule, and each alternative in the table above, would score. The safeguards are these: the rule is the project's starting idea in its simplest form, both numbers are medians worked out by code, and every version tried is listed with its training record. **You make the final choice.** If you would rather test a different version from the table, or a different threshold, say so before approving. The same applies to the second score and the dropped two-year-tone version: both the owner and Claude roughly knew how FY2022–FY2023 turned out when they were tried, so their likely results could be estimated too. That is one more reason the second score never counts as a pass.
- **The 2018 accounting change touches the main score too.** FY2019 training quarters compare a year under ASC 606 with FY2018, which was not restated. The known effect on FY2019 growth is at most about 1.3 points (FY2019 Q3). Removing it moves FY2019 Q2 (+9.28%) further above the +9.056% line, flips no quarter and leaves the training record at 10 of 24.
- **The pandemic distorts both scores.** The thresholds come mostly from before the pandemic, and FY2021 (the boom) is the comparison year for the main score in FY2022 and for the second score in FY2023. Neither score removes the effect completely.
- **Seasons leak into the signal.** The signal compares a quarter with the average of the previous four quarters, which mixes seasons. In training, January–March quarters average +0.07, while the other three seasons average −0.12 to −0.19. So January–March quarters lean towards "above". This is not corrected, because the brief defines the signal this way.
- **Sampling noise is large next to the threshold gap.** Each quarter's signal rests on 2,000 sampled reviews. Its standard error, the size of the wobble from sampling 2,000 reviews instead of all of them, is 0.064 to 0.078: about 0.072 in training and 0.075 in the held-out quarters.
- **The review mix changes inside training.** Amazon's automatic "Five Stars" titles end inside the training period (ASSUMPTIONS.md A2h), which can move the FY2019 Q2 to FY2020 Q2 signals. The held-out quarters come after it.
- **Real-time use would need the scraper.** Every review in a quarter is written before the quarter ends, and Logitech reports three to five weeks later, so the prediction would have been ready before each release. In real time, though, the reviews would have had to be collected live (Phase 3, on hold), not taken from a dataset published later.
