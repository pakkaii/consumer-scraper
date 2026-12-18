# Do Amazon reviews predict sales? Full report

*18–19 December 2026. Every number below comes from a committed result file; the file is named beside it. The short version is the [README](../README.md).*

## Contents

1. [Summary](#1-summary)
2. [Data](#2-data)
3. [Turning reviews into numbers](#3-turning-reviews-into-numbers)
4. [Test 1: Logitech review tone vs revenue growth](#4-test-1-logitech-review-tone-vs-revenue-growth)
5. [Test 2: PC shipments and Google searches](#5-test-2-pc-shipments-and-google-searches)
6. [Test 3: twelve companies](#6-test-3-twelve-companies)
7. [Explorations after the tests](#7-explorations-after-the-tests)
8. [What the results do and do not show](#8-what-the-results-do-and-do-not-show)
9. [How the work was kept honest](#9-how-the-work-was-kept-honest)
10. [Cost and engineering](#10-cost-and-engineering)
11. [File index](#11-file-index)

---

## 1. Summary

| # | What was tested | Result | Chance of luck | Pass mark | Verdict | Source |
|---|---|---|---:|---:|---|---|
| 1 | Logitech review tone → revenue growth above +9.06% | 3 of 8 quarters | 75.0% | 5% | does not pass | [phase7_results.md](phase7_results.md) |
| 2a | IDC PC shipments → Logitech growth speeding up | 11 of 14 | 9.49% | 2.5% | does not pass | [phase9_results.md](phase9_results.md) |
| 2b | Google searches → Logitech growth speeding up | 8 of 14 | 50.00% | 2.5% | does not pass | [phase9_results.md](phase9_results.md) |
| 3a | Review tone, 12 companies ranked each quarter | correlation +0.009 | 42.2% | 2% | does not pass | [phase10_results.md](phase10_results.md) |
| 3b | Star ratings, 12 companies ranked each quarter | correlation −0.067 | 88.6% | 2% | does not pass | [phase10_results.md](phase10_results.md) |
| E1 | Best of 120 delays and readings, against sales | best corrected chance | 6.8% | (5%) | nothing | [exploration3.md](exploration3.md) |
| E2 | Best of 80 versions, against share prices | best corrected chance | 79.0% | (5%) | nothing | [exploration_prices.md](exploration_prices.md) |

**Conclusion.** For these 13 consumer-product companies over 2015–2023, changes in the mood of Amazon US reviews did not predict reported sales (or, for the 10 with usable prices, share prices), by any route tried. The tests had a fair to good chance of finding a strong link (50–91% for tone, 97–100% for stars) and would probably have missed a weak one. The only pattern that recurs runs the wrong way for forecasting: reviews get slightly worse when sales are booming.

![Scoreboard](figures/01_scoreboard.png)

---

## 2. Data

### Reviews

- **Source:** Amazon Reviews 2023 (McAuley Lab; Hou et al. 2024, arXiv:2403.03952), Hugging Face `McAuley-Lab/Amazon-Reviews-2023`. Ten files, about 15 GB, from the Electronics, Video Games, Office Products, Cell Phones and Musical Instruments categories; about 4 million products and 85 million reviews scanned ([RUNBOOK.md](RUNBOOK.md)).
- **Marketplace:** never stated in the dataset; US-dollar prices and amazon.com links point to Amazon US.
- **End:** the dataset thins out from April 2023 and ends in September 2023, so every test stops at March 2023 or earlier for reviews.
- **Licence:** none. The maintainer released it "primarily for research purposes", so the repository is private, no review text is committed and reviewer IDs are replaced by a hashed review key ([ASSUMPTIONS.md](../ASSUMPTIONS.md) A11).

### Which products count

| Study | Products | Reviews | Rule |
|---|---:|---:|---|
| Logitech | 3,659 | 509,848 to September 2023, of which 504,523 fall in the quarters used (FY2015 Q1 to FY2023 Q4) | Store name is a Logitech store and the title names a Logitech brand; acquired brands counted only from their purchase dates; renewed listings and third-party accessories left out ([phase1_catalogue.md](phase1_catalogue.md), [phase2_reviews.md](phase2_reviews.md)) |
| 12 companies | 20,109 | 1,513,131 | Store name is the company's own brand; Garmin limited to Fitness-segment families, Nikon to cameras and lenses, Brother to printing and labelling, Turtle Beach adds ROCCAT from 1 June 2019 ([rules3.md](../rules3.md)) |

Product lists were built from titles and categories only and committed before any review was scored.

![Review coverage](figures/02_review_coverage.png)

### Outcomes

- **Sales:** net sales or the segment closest to the reviewed products, from each company's original quarterly filings. The year-earlier figure is always the one printed in the same document, so later restatements cannot move the answer. Where a company prints only year-to-date totals, the quarter is worked out by subtraction for both years.
- **Currency:** yen and won sales are converted at the European Central Bank's quarterly average rate for each quarter, including the year-earlier one ([fx12.csv](../data/financials/fx12.csv)).
- **Market data:** IDC's first-printed PC shipment growth (36 quarters, read in IDC's own releases); three manual Google Trends downloads on three different days; daily adjusted share prices from Yahoo Finance (explorations only).

---

## 3. Turning reviews into numbers

### The scoring model and rubric

Each review's title and the first 4,000 characters of its text were sent to TypeSafe's Jev decision model (`typesafe-ai/jev-1.14.0`, pinned) through Vercel AI Gateway, with the three questions in [rubric.md](../rubric.md) (version `v1-45b0bfc3`):

1. **Tone:** nine worded levels (*furious, very unhappy, unhappy, somewhat disappointed, mixed or neutral, fairly satisfied, satisfied, very happy, delighted*), placed evenly from −5 to +5.
2. **Main reason:** defect, durability, software or connectivity, design or comfort, performance, quality decline, price, other.
3. **Seller or shipping only:** such reviews are left out of tone averages.

The model never sees the star rating. Across the 97,191 third-test reviews it scored for tone, the average tone rises steadily with the stars, from −3.52 for one star to +3.36 for five, while still spreading reviews out within each star.

![Tone by star](figures/03_tone_by_stars.png)

### Agreement check

Claude scored 200 Logitech reviews twice, blind to the model's answers and the stars ([phase5_agreement.md](phase5_agreement.md)):

| Comparison | Same reason tag | Same seller flag | Tone within one level | Same side of zero | Correlation |
|---|---:|---:|---:|---:|---:|
| Jev vs Claude | 81% | 99% | 96% | 100% | 0.98 |
| Claude vs itself | 96% | 100% | 100% | 100% | 0.99 |

On the 100 reviews the model was least sure of, agreement on tone within a level fell to 25%; the model pulls uncertain answers towards the middle. Low-confidence tones (below 0.5: 1,225 of 72,000, or 1.7%, 23 to 47 per quarter) still count, as fixed in advance.

### Sampling and the signal

- **Sample:** an equal number of reviews per quarter, picked by lowest hashed review key, which is as good as random and blind to stars, length and product. Logitech: 2,000 per quarter, 72,000 in all. Third test: 250 per company per quarter, 99,000 in all.
- **Signal:** the quarter's mean tone (seller-only reviews left out) minus the mean of the previous four quarters' means. The star-rating signal is the same formula on the mean star rating of *every* review.
- **Drift check:** a fixed set of 50 reviews was re-scored before the third test's run; the average tone moved 0.0187 against an alarm level of 0.3 ([phase10_check.json](../data/phase10_check.json)).
- **Known confounds:** Amazon's automatic "Five Stars"-style titles cover about a quarter of reviews until 2019 and then vanish; seasonality; the pandemic. Test 3's within-quarter ranking cancels whatever hits every company at once.

---

## 4. Test 1: Logitech review tone vs revenue growth

**Plan** ([rules.md](../rules.md), tagged `phase7-prereg`, 20 Nov 2026). Predict "above" if the tone signal is above −0.09735, meaning Logitech's revenue grew more than 9.056% on a year earlier. Both thresholds are medians over the 24 training quarters FY2016 Q1 to FY2021 Q4. The eight held-out quarters FY2022 Q1 to FY2023 Q4 were predicted before their revenue was loaded. Pass: a shuffle chance below 5%.

**Training.** 10 of 24 right (a coin gets at least that 85% of the time); "same as last quarter" got 20 of 23. The rule was kept anyway, as pre-registered.

**Held-out result** ([phase7_results.md](phase7_results.md)):

| Quarter | Signal | Growth | Rule says | Actual | |
|---|---:|---:|---|---|---|
| FY2022 Q1 | +0.307 | +65.69% | above | above | hit |
| FY2022 Q2 | −0.041 | +3.91% | above | not above | miss |
| FY2022 Q3 | −0.048 | −2.07% | above | not above | miss |
| FY2022 Q4 | −0.040 | −19.92% | above | not above | miss |
| FY2023 Q1 | −0.264 | −11.60% | not above | not above | hit |
| FY2023 Q2 | −0.348 | −12.04% | not above | not above | hit |
| FY2023 Q3 | +0.050 | −22.22% | above | not above | miss |
| FY2023 Q4 | +0.035 | −21.94% | above | not above | miss |

- **3 of 8; chance of at least 3 by luck 75.0%. Does not pass.**
- Every miss was a close call: the signal was within two standard errors of the threshold.
- "Same as last quarter" got 7 of 8.
- A second score against two-year growth, added before approval to soften the pandemic base effect and never able to count as a pass, got 5 of 8 (64.3%).

![Test 1](figures/04_test1_logitech.png)

The signal's biggest move was a fall to −0.69 in FY2021 Q1 (April–June 2020), the first full pandemic quarter, just as Logitech's revenue began growing 23% to 117% a year. It peaked at +0.31 in FY2022 Q1, the last boom quarter before the slump. That is the opposite of a forecast.

---

## 5. Test 2: PC shipments and Google searches

**Why a different question.** Revenue growth is very persistent: "same as last quarter" was right 20 of 23 times in training. So test 2 ([rules2.md](../rules2.md)) asked whether growth would **speed up or slow down** compared with last quarter, which free forecasts cannot call well.

**Predictors, fixed in advance:**

- **IDC:** worldwide traditional PC shipment growth on a year earlier, from IDC's first preliminary release for the quarter, published about 8–12 days after it ends.
- **Google Trends:** search interest in the topic "Logitech", worldwide, the mean of three downloads made by hand on 21 Nov, 22 Nov and 18 Dec 2026, with their SHA-256 fingerprints committed.
- **Rule for both:** this quarter's predictor growth minus last quarter's; "faster" if above zero.
- **Test:** the exact chance, counting every arrangement, that dealing the 14 actual results at random scores at least as well; pass below 2.5% per predictor.

The predictions were tagged `phase9-predictions` before the revenue for FY2024 Q1 to FY2027 Q2 was loaded by two separate Claude agents reading independently, who agreed on all 14 quarters.

**Result** ([phase9_results.md](phase9_results.md)):

| | Score | Chance of luck |
|---|---:|---:|
| IDC PC shipments | **11 of 14** | 9.49% |
| Google Trends | 8 of 14 | 50.00% |
| Free forecast: comps ("faster" if growth slowed a year earlier) | 9 of 14 | 12.59% |
| Free forecast: always faster | 9 of 14 | 100% |
| Free forecast: same change as last quarter | 7 of 14 | 87.41% |
| A coin | 7 expected | |

![Test 2](figures/05_test2_scorecard.png)

- **Does not pass.** With 9 "faster" quarters, IDC needed 13 of 14.
- IDC's three misses: FY2025 Q4, FY2026 Q3 and FY2026 Q4. Two quarters are close calls by day count (FY2026 Q2, FY2027 Q1).
- **Only partly blind:** Claude's general knowledge runs to mid-2026 and it had seen IDC's recent figures, so only FY2027 Q1 and Q2 were truly blind. Both predictors got both right.
- Neighbouring quarters share market conditions, so 11 hits carry less evidence than 11 independent coin tosses would.

---

## 6. Test 3: twelve companies

### Design ([rules3.md](../rules3.md), tagged `phase10-prereg`, 16 Dec 2026)

**The question:** each quarter, do the companies whose reviews improved most against their own recent past also tend to be the ones whose sales growth picked up most?

**Companies.** Chosen by a fixed filter: publicly listed, a published sales line that closely matches the reviewed products, and at least 16 quarters with 500 or more reviews. Logitech was left out because its results had been seen.

| Company | Sales figure | Tested quarters |
|---|---|---:|
| Turtle Beach | Total revenue | 2015 Q2–2023 Q1 (32) |
| GoPro | Americas revenue | 2015 Q2–2023 Q1 (32) |
| Garmin | Fitness segment | 2015 Q2–2023 Q1 (32) |
| Nintendo | Net sales, the Americas | 2015 Q2–2023 Q1 (32) |
| Pilot | Americas segment, external sales | 2015 Q2–2023 Q1 (32) |
| Brother | Printing & Solutions, the two Americas lines | 2015 Q2–2023 Q1 (32) |
| Nikon | Imaging Products, external sales | 2015 Q2–2023 Q1 (32) |
| Spigen | Total sales | 2015 Q2–2023 Q1 (32) |
| Koss | Total net sales | 2015 Q2–2023 Q1 (32) |
| Roku | Player segment | 2017 Q4–2022 Q3 (20) |
| Fitbit | US revenue | 2015 Q3–2020 Q3 (21) |
| Arlo | Total revenue (pre-set fallback: its US line is unreadable for 2022 Q3) | 2018 Q3–2023 Q1 (19) |

**Outcome: pick-up in growth.** This quarter's sales growth on a year earlier minus last quarter's. Plain growth is so persistent that "same as last quarter" predicts it for free.

**Score.** Each quarter, rank the companies by signal and by pick-up, and take the rank correlation. Add up the quarters, each weighted by √(companies − 1), and scale. **Luck** is judged by giving each company's whole review history to a randomly chosen company's sales history, 100,000 times (seed 20261216). **Pass:** below 2%, stricter than 5% because two signals were tried. The direction was fixed: better reviews should go with a pick-up.

**What it could detect** (simulated in advance, [third_test_simulation.py](third_test_simulation.py)):

| True link strength | Tone, 250 reviews | Stars, all reviews |
|---|---:|---:|
| None (lucky pass) | about 2% | about 2% |
| 0.1 (weak) | 8–18% | 23–31% |
| 0.2 (moderate) | 25–57% | 74–86% |
| 0.3 (strong) | 50–91% | 97–100% |

### Order of work

1. Rules and code tagged `phase10-prereg`.
2. Product lists and sample plan committed.
3. Filings checked readable by helpers who reported only "readable" or "not readable": all 348 quarters.
4. 50-review model-drift check passed (0.0187 against 0.3).
5. 99,000 reviews scored, with no failures, no refusals and no missing reviews.
6. Both signals tagged `phase10-signals`.
7. Only then were the sales figures loaded by two readers (separate Claude agents) who never saw the signals: 358 of 360 company-quarters agreed exactly, and 2 (a Spigen subtraction) were settled against the documents. Each year-earlier figure was also cross-checked against the previous year's report: 298 of 312 matched within 0.05%. The 14 that did not are recasts, restatements or revised year-earlier columns (GoPro's geography change, Brother's move to IFRS, Spigen's corrected 2021, Arlo's revised 2018 Q4, and four Koss quarters whose revision carries no label); as the rules require, the figure printed in the current document was used.

### Results ([phase10_results.md](phase10_results.md))

| Signal | Average quarterly correlation | Chance of luck | Verdict |
|---|---:|---:|---|
| Review tone | +0.009 | 42.2% | does not pass |
| Star rating | −0.067 | 88.6% | does not pass |

![Test 3 null](figures/06_test3_null.png)

**Shown for information; none of this decides the verdict:**

| Check | Tone | Stars |
|---|---:|---:|
| After removing two free forecasts | −0.044 | −0.122 |
| Against plain sales growth | −0.134 | −0.172 |
| Without the flagged quarters | +0.055 (15.9%) | +0.001 |
| Only to 2019 Q4 | +0.104 (7.8%) | −0.017 |
| Only 2020 Q1 to 2021 Q4 | −0.156 | −0.171 |
| Only from 2022 Q1 | −0.078 | −0.085 |
| Leaving out each company in turn | −0.032 to +0.036 | −0.111 to +0.001 |
| Direction right | 174 of 348 (always guessing the commoner direction: 176) | 162 of 348 |

The free forecasts themselves did well: "minus the change a year earlier" correlates +0.388 (chance of luck under 0.1%). The pick-up in growth *is* predictable; the reviews just do not help predict it.

![Per-company](figures/07_test3_companies.png)

<p align="center"><img src="figures/08_test3_rank_cloud.png" alt="Rank cloud" width="560"></p>

Company by company, the links range from −0.29 (Turtle Beach) to +0.23 (Koss) for tone, about what chance alone produces with 19 to 32 quarters each. Logitech, shown for comparison only, is −0.40.

---

## 7. Explorations after the tests

At the owner's request, after the tests were scored, the same data was searched more widely. **These are not tests.** Each result is judged by a **corrected** chance of luck: how often the *best* of all the versions tried would look at least this good in a world where reviews and outcomes are unrelated. Both explorations were checked independently, including a recomputation of their key numbers.

![Explorations](figures/09_explorations.png)

### E1. Delays and readings, against sales ([exploration3.md](exploration3.md))

- **120 versions:** tone and stars × 5 readings × 2 sales targets × 6 delays (reviews from one quarter after to four quarters before the sales).
- **Best corrected chance: 6.8%,** for stars against growth one quarter later, with a *negative* correlation (−0.21). Nothing reaches 5%.
- **Two quarters of falling tone, then a worse quarter?** No: 49% of next quarters were below the median, against 50% by chance (75 cases).
- **Two quarters of rising tone:** 37% below the median (54 cases). The checker's shuffle test gives a one-sided chance of about 3–4%, but the pattern was picked after looking, sits outside the correction, and vanishes in the ranked version (+0.01). At most a lead for a fresh test.
- **The backwards pattern:** better tone or stars go with *lower* year-on-year growth at delays −1, 0 and +1 (about −0.13 to −0.21). It is as strong when reviews come after the sales, stays negative without any single company, but halves without Turtle Beach or Fitbit and weakens a lot without 2020–21.

### E2. Share prices ([exploration_prices.md](exploration_prices.md))

- **80 versions:** tone and stars × 5 readings × 2 return measures (raw, and against the home index: S&P 500, Nikkei 225, KOSDAQ) × 4 delays. 10 companies; Roku and Fitbit had no usable price data; Koss's January 2021 meme-stock quarter left out.
- **Best corrected chance: 79.0%.** The version an investor could actually use, this quarter's reviews against next quarter's return against the market, gives −0.016.
- Brother alone reaches +0.46, but with 10 companies one reaching that far happens about 12% of the time.
- Prices came from Yahoo Finance through the unofficial `yfinance` library, approved by the owner for personal research ([ASSUMPTIONS.md](../ASSUMPTIONS.md) A23).

---

## 8. What the results do and do not show

**They show:**

- No usable link between changes in Amazon review mood and the next quarters' sales (13 companies) or share returns (10 companies), 2015–2023.
- Star ratings, using every review, did no better than the model's reading of a sample, so sampling noise was not what hid a signal.
- Free forecasts (persistence, comparisons with a year earlier) carry real information that reviews do not add to.

**They do not show:**

- **That reviews do not matter to buyers.** Good reviews surely help individual products sell. The question here was narrower: whether a *company-wide change* in review mood foretells *company-wide* results.
- **That no weak link exists.** The simulation gave a weak link a 8–31% chance of being found.
- **That the match was perfect.** Six companies were measured on worldwide or total sales (Turtle Beach, Garmin, Nikon, Spigen, Koss and, after its pre-set fallback, Arlo), while the reviews are Amazon US only, and Amazon's share of each company's sales is unknown.

**Stated weaknesses** (all written into the rules before the results):

- The tests are not fully blind: Claude and the owner roughly knew how these companies had done.
- Logitech's failure shaped the later designs.
- Reviews partly describe products bought in earlier quarters.
- Neighbouring quarters are not independent.

---

## 9. How the work was kept honest

| Date | Commit or tag | What was locked |
|---|---|---|
| 20 Nov 2026 | `phase7-prereg` | Test 1 rule, thresholds, the eight predictions, code |
| 20 Nov 2026 | `phase9-prereg` | Test 2 rules and code |
| 16 Dec 2026 | `phase10-prereg` | Test 3 rules, rubric, scoring code, simulation |
| 18 Dec 2026 | `phase10-signals` | Test 3's 348 tone and star signals, before any sales figure |
| 18 Dec 2026 | `phase9-predictions` | Test 2's 28 predictions, before the held-out revenue |

- **Scoring code that refuses to run** unless the tags match GitHub, no pinned file has changed since its tag, the outcome file was first committed after the lock, and (test 2) the recomputed predictions equal the committed ones.
- **Outcomes read by two independent readers** (separate Claude agents), settled against the documents, and recorded in each file's note column.
- **Every quarter and company reported**, misses included.
- **Explorations walled off:** they can never change a verdict.
- **Limitation:** the GitHub CLI was not installed, so GitHub's own event log could not be used as outside proof of when tags were pushed. The commit times are recorded in each results file.

---

## 10. Cost and engineering

![Spend](figures/10_spend.png)

- **Model calls:** 171,061 requests through the spend controls, US$9.41 of a hard US$10.00 project cap ([ledger.csv](../data/ledger.csv)). That is 72,011 calls (US$3.98) for Logitech in November and 99,050 (US$5.43) for the third test in December. One request failed and succeeded on retry.
- **Spend controls:**
  - Every request is checked against per-run and project caps before it is sent and logged in a ledger.
  - Scoring goes in stages (10, 200, 1,000, then the rest) with a go-ahead at each.
  - Runs stop after five failures in a row, or if the gateway's cost figure and ours disagree by more than 20%.
  - Only one run can hold the lock at a time.
- **Code:** a Python 3.12 package (`src/tone_signal/`) with 186 tests covering the catalogue rules, sampling, spend caps and the pre-registration checks. The pipeline steps are in the [run-book](RUNBOOK.md).
- **Figures:** `uv run python -m tone_signal.figures` redraws every chart from the committed results, except the tone-by-stars chart, which also reads the star ratings in the local (git-ignored) third-test sample and is skipped if that file is missing.

---

## 11. File index

| Topic | Files |
|---|---|
| Plans | [rules.md](../rules.md), [rules2.md](../rules2.md), [rules3.md](../rules3.md), [rubric.md](../rubric.md) |
| Step reports | [phase1_catalogue.md](phase1_catalogue.md), [phase2_reviews.md](phase2_reviews.md), [phase5_scoring.md](phase5_scoring.md), [phase5_agreement.md](phase5_agreement.md), [phase6_signal.md](phase6_signal.md), [phase7_training.md](phase7_training.md), [phase7_results.md](phase7_results.md), [phase9_predictions.md](phase9_predictions.md), [phase9_results.md](phase9_results.md), [phase10_filings.md](phase10_filings.md), [phase10_results.md](phase10_results.md), [exploration3.md](exploration3.md), [exploration_prices.md](exploration_prices.md) |
| First test's report | [report.md](../report.md) |
| Decisions log | [ASSUMPTIONS.md](../ASSUMPTIONS.md) |
| Key data | `data/signal.csv`, `data/phase10_signals.csv`, `data/phase10_results.csv`, `data/phase9_results.csv`, `data/financials/`, `data/predictors/`, `data/ledger.csv` |
