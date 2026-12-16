# Third test: review tone across 12 companies

**Status:** approved by the owner on 16 Dec 2026, with 250 reviews per quarter and permission to read public filings outside Quartr. When this was written, no review had been scored for this test and no revenue had been loaded.

The first test ([rules.md](rules.md)) asked whether Amazon review tone tells you how Logitech's quarter went. It got 3 of 8, which is too few quarters to settle anything. This test asks the same question of 12 other companies at once.

## In one sentence

Each quarter, do the companies whose reviews improved most against their own recent past also tend to be the ones whose sales growth picked up most?

## Why compare companies with each other

- **It removes shared shocks.** The pandemic, shipping problems and Amazon's own changes (such as the automatic "Five Stars" titles) hit most companies at the same time. Ranking the companies within each quarter cancels whatever hit them all equally.
- **It gives far more data:** 348 company-quarters instead of 8.
- **It is how the published studies did it.** We found no study that tested one company's quarterly sales.

## The companies and the sales figure used for each

The companies passed a fixed filter: publicly listed, a published sales figure that closely matches the reviewed products, and at least 16 listed quarters with 500 or more reviews. The closeness of the match was a judgement, made without using their sales results.

The sales figure is the one nearest to US sales of the reviewed products that we could confirm is published every quarter under one definition.

| Company | Sales figure | Quarters tested | Count |
|---|---|---|---:|
| Turtle Beach | Total revenue | 2015 Q2 to 2023 Q1 | 32 |
| GoPro | Americas revenue | 2015 Q2 to 2023 Q1 | 32 |
| Garmin | Fitness segment | 2015 Q2 to 2023 Q1 | 32 |
| Nintendo | Total sales, the Americas | 2015 Q2 to 2023 Q1 | 32 |
| Pilot | Americas segment, external sales | 2015 Q2 to 2023 Q1 | 32 |
| Brother | Printing & Solutions: the two Americas lines added together | 2015 Q2 to 2023 Q1 | 32 |
| Nikon | Imaging Products, external sales | 2015 Q2 to 2023 Q1 | 32 |
| Spigen | Total sales | 2015 Q2 to 2023 Q1 | 32 |
| Koss | Total net sales | 2015 Q2 to 2023 Q1 | 32 |
| Roku | Player segment, old definition | 2017 Q4 to 2022 Q3 | 20 |
| Fitbit | US revenue | 2015 Q3 to 2020 Q3 | 21 |
| Arlo | US revenue | 2018 Q3 to 2023 Q1 | 19 |

- **Why some use total sales:** Nikon, Garmin and Koss give no usable regional split for these products over the whole period. Turtle Beach and Spigen do publish one, but we could confirm it only for later years.
- **Fallbacks, fixed now:** if the Americas or US figure can't be read for the whole window, GoPro, Fitbit and Arlo switch to total revenue for every quarter. The other nine have no fallback. No other sales figure may be swapped in.
- **Quarters are calendar quarters.** All 12 companies' fiscal quarters line up with them, to within a few days.
- **The start** is set by the reviews, which are used from April 2014: the first signal needs four earlier quarters. **The end** is the last full quarter before the review dataset thins out.
- **Logitech is left out** because its results have already been seen. Its score is shown beside the result and never counts.

## Two signals

Both use the same formula as the first test: **this quarter's average minus the average of the previous four quarters.**

1. **Tone:** the mean tone of 250 reviews per company per quarter, scored by the same pinned model and the same [rubric.md](rubric.md) as Logitech.
2. **Star rating:** the mean star rating of *all* the company's reviews in the quarter. This costs nothing and has much less sampling noise. It also shows whether reading the text adds anything to the stars.

Two signals mean two chances to get lucky, so the pass mark below is made stricter.

### Which reviews count

- A product counts if Amazon's store name for it is the company's own brand, ignoring upper and lower case. Amazon Renewed and other sellers' accessories are left out.
- **Garmin:** only product families that Garmin's annual reports place in its Fitness segment. Watches listed under Outdoor, such as fēnix and Instinct, are left out.
- **Nikon:** cameras, lenses and their accessories only, not binoculars or rangefinders.
- **Brother:** printers, scanners, labellers and their supplies only.
- **Turtle Beach:** ROCCAT products are added from 1 June 2019, the day after it was bought.
- The product lists are built from titles and categories only. They are committed before any review is scored.
- The same review appearing in two Amazon categories counts once.
- **Picking the 250:** the number is fixed before scoring and never raised afterwards. The reviews with the lowest review keys are taken, as in the first test. Keys are random codes, so stars, length and product play no part.
- **Seller or shipping reviews** are left out of the tone average, as before.
- A company-quarter with fewer than 100 usable reviews gets no average, and any signal that needs it is left out. On current counts none is that low.

## What counts as the actual result

**Pick-up in growth:** this quarter's sales growth on a year earlier, minus last quarter's growth on a year earlier.

- **Why not plain growth?** Growth is very persistent, so "same as last quarter" already forecasts it well for free. Using the change means a signal only scores if it knows something that free forecast doesn't. The second test uses the same idea.
- **Year-earlier figures** are the ones printed in the same document as the current quarter, so a later restatement cannot change the answer. Last quarter's growth comes from last quarter's own document.
- **Documents read:** each company's tested quarters plus the one before, which the first change in growth needs.
- **Cumulative reports:** where a company prints only year-to-date figures, the quarter is worked out by subtraction, for both years, from the original documents.
- **Currency:** yen and won sales are converted to US dollars at the average European Central Bank rate. Any subtraction is done first, and each quarter, including the year-earlier one, uses its own quarter's rate. Otherwise a fall in the yen would look like strong sales at four companies at once.
- **No other adjustment** is made for acquisitions, accounting changes or extra weeks. Affected quarters are scored as normal and flagged (see below).

## The score

1. In each quarter, rank the companies by signal and rank them by pick-up in growth. Only companies with both are ranked. Tied values share the average rank.
2. Work out the correlation between the two rankings. It runs from −1 (exactly opposite) through 0 (no link) to +1 (perfect match).
3. Add up the 32 quarterly scores, each weighted by the square root of the number of companies that quarter minus one, so fuller quarters count more.
4. Divide by the total's natural spread: the square root of the sum of the squares of every company-quarter's contribution. This puts scores built from different numbers of quarters on the same footing.

Nothing is fitted: no thresholds or weights are chosen from the data, so there is no training period and every quarter counts.

## How the result is judged

- **The shuffle test:** give each company's whole review history to a randomly chosen company's sales history, 100,000 times, with random seed 20261216. Shuffling whole histories keeps each company's own ups and downs intact.
  - The ranks are fixed before shuffling. Where a short history is matched with quarters it doesn't cover, those quarters contribute nothing.
  - The chance of luck is (1 + the number of shuffled scores at least as high as the real one) ÷ 100,001.
- **Pass mark:** a signal passes if that chance is **below 2%**. Two signals at 2% each keep the chance of any lucky pass at about 4% or less.
- **Direction is fixed now:** better reviews should go with a pick-up in sales. If the link comes out strongly *negative*, as it looked for Logitech, that is reported but is not a pass.
- **Verdict:** tone and star rating are each reported as pass or fail by this test, and nothing else decides it. The main question is tone, so a pass by stars alone reads "stars pass, tone does not".

### A label for any pass: does it add to free forecasts?

Growth changes are partly predictable for free, because a jump often reverses and because a strong quarter makes the next year's comparison harder. So each signal is also scored after removing what two free forecasts explain: last quarter's change in growth, and the change in growth a year earlier.

- **How:** within each quarter, the growth ranks are regressed on the ranks of the two forecasts. The signal is then scored against what is left over, using the same shuffle and the same 2% mark.
- **Which quarters:** only company-quarters where both forecasts exist.
- **What it does:** a signal that passes the main test but not this one is labelled "passes, but not shown to add to free forecasts". The label never changes a pass or fail.

### Shown beside the result, never deciding it

- The same score against plain sales growth, and the two free forecasts scored alone.
- How often the signal got the direction right, with the score from always guessing the more common direction.
- The result without the flagged quarters, and with each company left out in turn.
- The periods before, during and after the pandemic (to 2019 Q4, 2020 Q1 to 2021 Q4, and from 2022 Q1).
- Each company on its own, and Logitech.

### Flagged quarters, fixed now

| Company | Event | Flagged quarters |
|---|---|---|
| Turtle Beach | New revenue accounting in 2018, earlier years not restated | 2018 Q1 to 2019 Q1 |
| Turtle Beach | Bought ROCCAT, 31 May 2019 | 2019 Q2 to 2020 Q3 |
| Garmin | Bought Tacx, 1 April 2019 | 2019 Q2 to 2020 Q2 |
| Garmin | Extra week in the final quarter of 2016 and of 2022 | 2016 Q4, 2017 Q1, 2017 Q4, 2018 Q1, 2022 Q4, 2023 Q1 |
| Nikon | New accounting standard | 2016 Q2 to 2017 Q2 |
| Nikon | Factories moved out of the segment in April 2021, with the year before restated | 2021 Q2 |

We have not checked how the other companies handled the 2018 revenue accounting change. That and any other break found later is described in the report but not added to this list.

## What this test can and cannot show

I ran the test on made-up data 4,000 times per setting ([docs/third_test_simulation.py](docs/third_test_simulation.py)). "Link strength" is the correlation between a company's true change in tone and its pick-up in growth.

| True link strength | Tone, 250 reviews | Tone, 500 reviews | Star rating, all reviews |
|---|---:|---:|---:|
| None (a lucky pass) | about 2% | about 2% | about 2% |
| 0.1 (weak) | 8–18% | 13–22% | 23–31% |
| 0.2 (moderate) | 25–57% | 40–72% | 74–86% |
| 0.3 (strong) | 50–91% | 74–97% | 97–100% |

The lower figure in each range assumes these companies' reviews move half as much as Logitech's did. The star column assumes stars carry the link as well as tone does.

- **A weak link would probably be missed.** The published studies found effects of roughly the weak kind, so a fail would not prove that tone is useless.
- **A strong link has a fair to good chance of being found,** so a fail would make one less likely, but would not rule it out.
- **A lucky pass is possible.** With two signals, the chance that at least one passes by luck is about 4%.
- **Even a pass is about the past:** 12 consumer-product companies from 2015 to 2023, using reviews that were still on Amazon in 2023. It would not be a trading rule.

## Known weaknesses, stated before the test

- **The test is not blind.** All of these quarters are in the past. Claude knows from general knowledge roughly how some of these companies did. The helpers that checked the filings also had sales figures on screen, though they reported none. The safeguards are that nothing is fitted, the direction is fixed in advance, and all results are reported.
- **Logitech's result shaped this design.** We chose to test more companies after Logitech failed, and chose pick-up in growth after seeing that plain growth is persistent.
- **This is the third test in the project.** Its report will say so and list all three.
- **The match between reviews and sales is uneven.** Turtle Beach, Garmin, Nikon, Spigen and Koss are measured on worldwide or total sales. Brother's lines include business buyers, and Nintendo's include downloads.
- **Reviews follow sales with a delay,** so a quarter's reviews partly describe products bought earlier.
- **Amazon's share of these companies' sales varies,** and for several it is not disclosed.

## Cost

About 396 company-quarters need a tone average, which is about **99,000 reviews**. At the Logitech rate that is about **$5.50**. The ledger shows $3.98 spent of the $10.00 project cap, so about $6.02 is left.

- The $4.50 and 75,000-call limits per run mean this takes two runs. No cap needs to change.
- The price of the scoring model is checked again before the first run.
- Scoring goes in stages of 10, 200 and 1,000 reviews, then the rest, with a stop for your go-ahead after each.
- Going to 500 reviews per quarter would cost about $11 and need the project cap raised to about $16. It helps mainly if the link is moderate.

## Order of work, once approved

1. Write the scoring code and its tests. Commit them with this file, tag the commit `phase10-prereg` and push it.
2. Build and commit the product lists and the sample plan.
3. Check that every document needed can be opened. Separate helpers do this and report only "readable" or "not readable" for each company and quarter, never a figure.
   - A quarter whose documents can't be read is left out, the fallbacks above are applied, and a company with fewer than 12 usable quarters is dropped.
   - That list is committed before any review is scored, and no company or quarter may be dropped by choice afterwards. If a figure listed as readable turns out not to be, it is left out and reported.
4. Score the reviews again for the 50-review check set. If the average tone has moved by more than 0.3, stop, because the model has changed. Otherwise score the sample.
5. Compute both signals, commit them, tag the commit `phase10-signals` and push it.
6. Only then load the sales figures, with two independent readers who are not shown the signals. Settle any differences against the documents, commit, and score.
7. **The scoring code refuses to run** unless both tags match GitHub, the rules, code and signals are unchanged since their tags, and the sales file was first committed after `phase10-signals`.
8. Report every company and quarter, misses included.

## The owner's decisions, 16 Dec 2026

1. The plan is approved, including the 12 companies and the two signals.
2. 250 reviews per quarter.
3. Claude may read public filings outside Quartr, one at a time: the SEC (US), EDINET (Japan), DART (Korea) and the companies' own investor pages.
   - **Spigen is the main risk:** its Korean filings before 2024 have not been opened yet. If they can't be read, step 3 drops it.
