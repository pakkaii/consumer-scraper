# Does Amazon review tone tell you how Logitech's quarter went?

**Short answer: not in this test.** A quarterly tone signal built from Logitech's Amazon US reviews was used to predict whether revenue in the quarter just ended had grown faster than usual. The prediction would have been ready before Logitech reported, because every review in a quarter is written before the quarter ends and results come three to five weeks later.

On the eight quarters held out for the test (FY2022 Q1 to FY2023 Q4, April 2021 to March 2023), the rule got **3 of 8** right. A random deal of the same results does at least that well 75% of the time, so the pre-registered test is not passed. On the 24 earlier quarters used to set the rule, the signal had no link with revenue growth either. If anything, tone and growth moved in opposite directions.

Eight quarters cannot prove that review tone is useless. Through the sharpest turn in Logitech's recent history, the rule kept saying "above" for five quarters when revenue growth was below the line. Simply assuming that last quarter's pattern would repeat did better.

## What was built

- **Reviews:** Logitech-brand reviews from the public Amazon Reviews 2023 dataset (McAuley Lab), which ends in September 2023. 2,000 reviews were sampled from each fiscal quarter, FY2015 to FY2023, 72,000 in all.
- **Tone:** each review was scored for tone from −5 to +5 by Jev, a pinned decision model reached through Vercel's AI Gateway, following [rubric.md](rubric.md). The Jev scoring cost US$3.98 by the ledger ([data/ledger.csv](data/ledger.csv)). The Claude work ran on a subscription plan, with usage listed in the README.
- **Signal:** a quarter's mean tone minus the mean of the previous four quarters, in [data/signal.csv](data/signal.csv). See [docs/phase6_signal.md](docs/phase6_signal.md).
- **Revenue:** Logitech's net sales, read twice from Quartr by two Claude agents working independently, which agreed on every figure.
  - **Held-out quarters:** from the original 10-Q and 10-K filings.
  - **Training quarters:** from the quarterly tables in later 10-Ks (FY2015 to FY2020, latest figures) and from the FY2021 earnings releases.

## The test

The rule, its thresholds and all eight predictions were written into [rules.md](rules.md) and committed. That commit was tagged `phase7-prereg` and pushed to GitHub (547dd26, 20 Nov 2026 22:06). Only after that was any held-out revenue loaded, in a separate commit (3865b2d, 22:10). The scoring code refuses to run if that order is broken.

**The rule:** if a quarter's signal is above −0.097, predict that the same quarter's revenue grew more than 9.06% on a year earlier. Both numbers are medians of the 24 training quarters (FY2016 to FY2021).

| Quarter | Signal | Rule says | Revenue growth | Actual | Result |
|---|---:|---|---:|---|---|
| FY2022 Q1 | +0.307 | above | +65.7% | above | hit |
| FY2022 Q2 | −0.041 | above\* | +3.9% | not above | miss |
| FY2022 Q3 | −0.048 | above\* | −2.1% | not above | miss |
| FY2022 Q4 | −0.040 | above\* | −19.9% | not above | miss |
| FY2023 Q1 | −0.264 | not above | −11.6% | not above | hit |
| FY2023 Q2 | −0.348 | not above | −12.0% | not above | hit |
| FY2023 Q3 | +0.050 | above\* | −22.2% | not above | miss |
| FY2023 Q4 | +0.035 | above\* | −21.9% | not above | miss |

\*Close call: the signal is within two standard errors of the line, so a different sample of reviews could have flipped the prediction. All five misses were close calls.

**How to read 3 of 8:**

- **Score against chance:** only one held-out quarter grew faster than 9.06%. The rule said "above" six times, so the most it could have scored was 3 of 8, and that is what it got. Random guessing with the same split averages 2.5. The pre-registered shuffle test gives a 75% chance of 3 or more by luck. **Verdict: does not pass.**
- **Simple comparisons:** "same as last quarter" (predict this quarter lands on the same side of 9.06% as the last one) scored 7 of 8, and so did "always not above". The review signal did worse than both.
- **Second score:** this was added before approval, at the owner's request, to soften the pandemic base effect. It checks the same eight predictions against growth on two years earlier (above +22.13%) and gets 5 of 8. That is no better than the free alternatives:
  - five quarters were above, so "always above" also scores 5 of 8;
  - random guessing with the rule's split averages 4.5;
  - "same as last quarter" scores 7 of 8;
  - the chance of 5 or more by luck is 64%.

  Under rules.md it never counts as a pass.
- **Training quarters:** the rule got 10 of 24 on them, while "same as last quarter" got 20 of 23.

Full detail: [docs/phase7_results.md](docs/phase7_results.md), [docs/phase7_training.md](docs/phase7_training.md), [data/backtest_results.csv](data/backtest_results.csv).

![Signal and revenue growth](charts/phase7_results.png)

## Beside the signal (not scored)

Two things investors watch at each earnings release are drawn next to the signal, following rules fixed in rules.md before the results were loaded:
- **The outlook change:** whether Logitech raised, held or lowered its full-year outlook against the previous release.
- **The share-price move:** LOGI's move from the close before the news to the close after it, minus the S&P 500's move over the same days.

Neither is scored and no test was run on them, so they are for looking, not for conclusions. Quartr holds Logitech's releases from FY2018 Q1 on, so both start there.

| Quarter reported | Release (US date) | Outlook for | Outlook change | Share price less S&P 500 |
|---|---|---|---|---:|
| FY2022 Q1 | 26 Jul 2021 | FY2022 | held | −9.8% |
| FY2022 Q2 | 25 Oct 2021 | FY2022 | held | −5.9% |
| FY2022 Q3 | 24 Jan 2022 | FY2022 | raised | +5.7% |
| FY2022 Q4 | 2 May 2022 | FY2023 | new (in fact a cut, see below) | −3.6% |
| FY2023 Q1 | 25 Jul 2022 | FY2023 | lowered | +4.3% |
| FY2023 Q2 | 24 Oct 2022 | FY2023 | held | +9.4% |
| FY2023 Q3 | 23 Jan 2023 | FY2023 | lowered | +0.7% |
| FY2023 Q4 | 1 May 2023 | FY2024 | none (first-half outlook only) | +5.0% |

![Guidance and share-price moves beside the signal](charts/phase7_guidance_and_price.png)

**What the charts show:**
- **Three cuts to the FY2023 outlook, with mixed reactions:**
  - **May 2022:** the release cut an outlook given earlier, to remove sales in Ukraine and Russia. The chart rules show every Q4 release as "new". The shares fell 3.6% against the index.
  - **July 2022:** a larger cut. The shares rose 4.3% against the index.
  - **January 2023:** the cut had been announced earlier that month. The release window catches only the repeat, not the day the cut was first announced, which the project has no price window for.

  One clean window, in July 2022, is far too few to say how the shares respond to cuts.
- **Tone and the cuts:** the signal was low in the two quarters around the July 2022 cut, but it was back above the line by January 2023.

**Notes on the method** (all in [data/release_events.csv](data/release_events.csv)):
- **Timing:** every release carries a US date the day before an 8:30 a.m. New York call. No release prints its own time, so the window starts at the last close before the call. That assumes the news came out after that close. If any came out during trading hours that day, part of the move is missed.
- **One time replaced:** for FY2021 Q4, Quartr's timestamp falls nine hours after the call printed in the release, so it cannot be the start of the call. The printed call time is used instead, which moves the window a day earlier and turns the move from +2.3% into −3.3%. This quarter is not in the table above.
- **A gap in rules.md:** it does not say what to do when one release gives sales growth in words ("high single digits") and the next gives numbers. In those two cases (FY2019 Q1 and FY2021 Q1), the chart uses non-GAAP operating income instead.
- **No earlier release:** FY2018 Q1 has no earlier release in Quartr to compare with, so it shows as "not comparable".
- **After the results:** the last three choices were made after the held-out results were loaded. They are recorded in ASSUMPTIONS.md A21. That is acceptable only because nothing here is scored.

## What eight quarters can and cannot show

- **Sample:** 32 quarters have a signal. 24 were used to set the rule and 8 were held out. There is one score per held-out quarter, and neighbouring quarters are alike, so the eight results carry less information than eight separate tries.
- **What a pass would have needed:** with the rule's six-to-two split, only one outcome could have passed the 5% test: exactly six quarters above 9.06% with all eight predictions right. Only one quarter was above, so a pass was impossible whatever the signal did.
- **How much the hit count can say:** with only one "above" quarter, the rule could score at most 3. So the hit count says little about how accurate the signal is, in either direction.
- **What this cannot show:** that tone is useless, or that it would fail for other companies, other years or other marketplaces.
- **What it does show:**
  - This rule, at this threshold, said "above" through most of the FY2022–FY2023 slowdown.
  - It did worse than assuming the last quarter would repeat.
  - Over the 24 training quarters, it showed no sign of the link it was built on.
- **What would test the idea properly:** many more quarters, or many companies. The review dataset stops in September 2023, and live collection from Amazon is closed (ASSUMPTIONS.md A3), so that would need a licensed review dataset.

**Disclosure:** Claude wrote the rule already knowing, from general knowledge, roughly how Logitech's revenue moved in FY2022 and FY2023, and the owner knew too when asking for the second score. The safeguards were these: the rule is the simplest form of the starting idea, both thresholds were computed by code, every version tried is listed in rules.md with its training score, the owner approved the rule before any held-out figure was loaded, and the verdict rests on the main score alone.

## What would most people miss here that an expert would not?

1. **A hit rate means nothing without the base rate.** "3 of 8" sounds poor and "5 of 8" sounds respectable, but both are what chance would give here. What decided the score was how many quarters grew fast, not what the reviews said. Only one of the eight did, so "always not above" scored 7 of 8 without looking at a single review. The right questions are whether the signal beat a random deal of the same results, and whether it beat the free forecast that next quarter looks like this one. Here it beat neither.

2. **Review tone can move against sales, exactly at turning points.** In this project's data, tone fell hardest when sales soared. In FY2021 Q1 to Q3 (April to December 2020) the signal was −0.69, −0.37 and −0.27, while revenue grew 23% to 85%. Over the training years, the year-on-year change in tone moved against revenue growth (a rank correlation of −0.71). The reviews in those quarters complained more about defects (5.9% of reviews against about 3% before) and durability (16% against about 11%). So a simple "happier customers means more sales" rule pointed the wrong way at the moment it mattered most.

   Why this happened was not tested. One possibility, which this data cannot check, is that a buying rush brings different buyers and strained supply. Any review signal needs to separate what changed in the reviews from what changed in demand.

3. **A forecast has to beat what is already public.** Revenue growth is very persistent: "same as last quarter" was right 20 of 23 times in training and 7 of 8 in the test. Logitech also usually gives a full-year outlook with each release, and it cut its FY2023 outlook three times. A review signal only has value if it adds to those free forecasts. For an investor, the usual target is the gap between results and what the market already expects, not growth itself. That idea is not tested here, because the project holds no data on market expectations. A signal that correctly says "revenue is falling" adds nothing if everyone already expects it.
