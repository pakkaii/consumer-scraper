# Second test: free market data

**Status:** approved by the owner on 20 Nov 2026, before any predictor value or held-out revenue was collected. Choices made at approval:
- Claude reads IDC's public releases one at a time in the browser pane (option b below).
- The forward test is included.

The scoring code is `src/tone_signal/backtest2.py`.

The first test (rules.md) asked whether Amazon review tone predicts revenue growth. It did not. This second test asks whether two free, public series that come out *before* Logitech reports can tell whether its revenue growth is **speeding up or slowing down** each quarter.

## Why the question changes

Revenue growth is very persistent. "Same as last quarter" was right 20 of 23 times in training and 7 of 8 in the first test, so a signal that only says whether growth is high or low adds little to that free forecast. Whether growth speeds up or slows down is much harder to forecast for free. On the 30 training quarters FY2016 Q3 to FY2023 Q4, using Logitech's revenue only:

| Free forecast | Training record |
|---|---|
| Same change as last quarter | 16 of 30 |
| Always "slower" | 16 of 30 |
| Always "faster" | 14 of 30 |
| Comps: "faster" if growth slowed in the same quarter a year earlier | 16 of 27 |

All four are close to a coin, so there is room for a real signal to show.

## The two predictors

Both were chosen without computing their relationship with Logitech's revenue in any period.

### 1. Worldwide PC shipments (IDC)

- **Why:** PCs are the market most of Logitech's products plug into. (This reason draws on general knowledge of the 2020 boom and 2022 slump, which were also Logitech's, so it is not free of hindsight.)
- **What is measured:** IDC's worldwide traditional PC shipment growth on a year earlier, as printed in IDC's worldwide table, to the precision printed. It is taken from **IDC's first press release covering that calendar quarter**, which IDC labels preliminary and publishes about 8–12 days after the quarter ends, well before Logitech reports. If the release gives words only (for example "flat"), the growth is worked out from the units in its table.
- **Allowed sources, in this order:** IDC's own release page, IDC's Business Wire copy, then the earliest Wayback Machine copy of either. News articles quoting IDC never count. A quarter "cannot be found" only if none of these holds the release.
- **Each quarter's own first print is used for both terms of the signal.** The revised prior-year figure in a later release is never used.
- **Collection:** two people (or one person and Claude reading saved copies) record each value separately, with the URL, release date and the quoted line, and any disagreement is settled and reported before the predictions are committed. *Who collects is an open choice; see "What needs the owner".*
- **Gaps:**
  - A signal is computed only when both of its quarters come from the same firm.
  - If an IDC release is missing, Gartner's first prints are used for **both** quarters of that signal.
  - If neither firm has a usable pair, that quarter is marked "no prediction" and **counts as a miss**.
  - Gaps are counted and reported over the 15 quarters the held-out signals need (FY2023 Q4 to FY2027 Q2), and in training. **No predictor is ever dropped**: both are always scored.

### 2. Google search interest in Logitech (Google Trends)

- **Settings:** the topic "Logitech" (Google's entity ID `/m/01sgwn`, which groups all spellings and languages), worldwide, all categories, web search, from **1 January 2004 to 31 October 2026**. The fixed end date means every download covers the same months.
- **Exact page:** `https://trends.google.com/trends/explore?date=2004-01-01%202026-10-31&q=%2Fm%2F01sgwn` (no country set means worldwide, and no property set means web search).
- **Fallback, decided now:** if the topic is not offered, the search term `logitech` is used with the same settings.
- **Collection:** Google's terms do not allow automated downloads, so **the owner downloads the CSV by hand** on three different days.
  - The first three successful downloads are binding. A download is never repeated because its contents look odd.
  - The files are kept unchanged, and their dates and SHA-256 fingerprints are committed.
  - Any "data collection change" note Google shows on the chart is recorded.
- **What is computed:**
  - For each file separately: the mean of each fiscal quarter's three monthly values, then its growth on the same quarter a year earlier. A value shown as "<1" counts as 0.5.
  - Then the mean of the three files' growth figures, then the signal.
  - Nothing is rounded along the way.
- **Close calls:** if a quarter's signal is smaller than the spread of that signal across the three files, it is flagged as a close call.
- **Not a real-time series:** these values are a 2026 download of Google's history, not what anyone could have seen at the time. Google re-samples history.

### Considered and not used

- **US Census store sales:** leave out Amazon and include appliances.
- **Circana's video-game posts:** changed definition in 2016 and 2019–20.
- **Import statistics:** cannot separate webcams.

Using fewer predictors also lowers the chance of a lucky pass.

## The rule (no numbers are fitted)

For each predictor separately:

- **Signal:** this quarter's predictor growth minus last quarter's predictor growth. Positive means the market sped up.
- **Prediction:** "faster" if the signal is above zero, otherwise "slower". IDC values are compared as printed (one decimal place), so a signal of exactly 0.0 is possible. It counts as "slower", is flagged as a close call, and the number of such ties is reported.
- **Actual result:** "faster" if Logitech's revenue growth on a year earlier this quarter is above the same figure for last quarter, otherwise "slower". Revenue figures are not rounded.
- **Hit:** the prediction matches the actual result.

## Quarters

| Logitech quarter | Months | IDC quarter | Trends months |
|---|---|---|---|
| Q1 | April to June | calendar Q2 | Apr, May, Jun |
| Q2 | July to September | calendar Q3 | Jul, Aug, Sep |
| Q3 | October to December | calendar Q4 | Oct, Nov, Dec |
| Q4 | January to March | calendar Q1 of the next year | Jan, Feb, Mar |

Logitech's quarters end on a Friday and can differ from calendar quarters by a few days.

- **Training (description only):** FY2016 Q2 to FY2023 Q4, 31 quarters, for the predictors. The baselines that need an earlier change start a quarter later, at 30 quarters.
- **Held out (the test):** FY2024 Q1 to FY2027 Q2 (April 2023 to September 2026), **14 quarters**.
  - Quartr lists Logitech's 10-Q and 10-K filings for all of them. Only the document list was viewed, with no figures from them.
  - None of their figures has been loaded.
- **Revenue measurement:** the same rules as the first test.
  - Revenue comes from the original 10-Q and 10-K, and the year-earlier figure is the one printed in the same filing.
  - Q4 is the 10-K full year minus the Q3 10-Q's nine months.
  - "Last quarter's growth" for FY2024 Q1 is FY2023 Q4's growth as measured in the first test (−21.94%).
  - Each quarter's length comes from the quarter-end dates in `config.toml`, which were taken from Logitech's filings in Phase 0. A day-adjusted direction (sales per day) is reported, unscored. A quarter whose day-adjusted direction differs from its actual result is flagged as a close call.

## How the result is judged

- **The test, per predictor:** the exact chance that randomly dealing the 14 actual results to the quarters would score at least as well as the predictor did, keeping its 14 predictions fixed. This is worked out exactly by counting every arrangement, not by random draws.
- **Verdict:**
  - A predictor **passes** if that chance is below **2.5%**.
  - The test **passes** if at least one predictor passes, and the verdict names which.
  - The report opens with this verdict and nothing else decides it.
- **The pass mark depends on how the results split.**
  - The score needed depends on how many quarters the predictor calls "faster" and how many actually were.
  - Some splits need 12 of 14, others 13 of 14, and a lopsided split (where the two counts differ by three or more) can make a pass impossible, as in the first test.
  - When the predictions are committed, the code writes a table giving, for every possible number of "faster" quarters, the exact score needed to pass.
- **How likely a real signal is to pass:**

  | Predictor accuracy | Chance of 12 or more | Chance of 13 or more |
  |---|---|---|
  | 75% | 28% | 10% |
  | 85% | 65% | 36% |

  A miss is therefore weak evidence against a predictor.
- **Comparisons reported beside the result, each with its own exact chance:**
  - same change as last quarter;
  - the comps rule ("faster" if growth slowed in the same quarter a year earlier);
  - always "slower" and always "faster";
  - a coin (expected 7 of 14, with its spread).
- **A pass that adds nothing:** if a predictor passes but scores no better than the best of these free forecasts, the verdict says it "passes the shuffle test but adds nothing over free forecasts".
- **Also reported, not scored, and computed before any held-out revenue is loaded:**
  - **The size of the change:** for each predictor, a one-number model fitted on the training quarters (Logitech's change in growth equals b times the predictor's change). It is compared with predicting "no change" by the mean absolute error in percentage points. b depends mostly on the pandemic quarters, and the training revenue mixes later 10-K tables with original filings.
  - **Both predictors together:** how often they agree, and how they score when they do.

## What 14 quarters can and cannot show

- **More than the first test:** a balanced question over 14 quarters gives a real signal a chance to pass. The first test could pass only with a perfect score on one particular outcome.
- **Still small:** see the table above. A pass would still cover one company over three and a half years.
- **Not independent:** neighbouring quarters share market conditions, and both the predictors and the target are growth on a year earlier, so a shock a year earlier sets both directions mechanically. The comps comparison exists to show this.

## Known weaknesses, stated before the test

- **This test is only partly blind.** Claude's general knowledge runs to mid-2026, so it knows roughly how both the PC market and Logitech's revenue moved in FY2024 to FY2026. It has also seen IDC's 2025–2026 figures during this research. It could therefore roughly estimate, before this plan is approved, how the IDC predictor will score on about 12 of the 14 held-out quarters. Fixing no numbers does not remove this. The owner may know too.
  - Only FY2027 Q1 and Q2 (April to September 2026) fall after Claude's knowledge. They are reported separately, though not scored separately.
  - The research step also saw two things incidentally, neither recorded nor used:
    - Logitech's first-half FY2024 outlook, in a March 2023 press release.
    - A gaming growth figure in a search summary, for an unstated quarter, so it may be a held-out quarter.
  - **You make the final choice of predictors.** A **forward test** (below) is the only part that is fully blind.
- **A known break inside the held-out quarters.** IDC's first prints show −4.9% for April to June 2026 (FY2027 Q1) and −20.1% for July to September 2026 (FY2027 Q2). IDC puts the second mainly down to stock bought earlier in the year ahead of memory-driven price rises, so the quarters before it may have been lifted. **Misses in these quarters still count.**
- **Search interest is a share, not a volume.** It measures Logitech's share of all Google searches. Growth in total searches, and searches moving to Amazon or AI assistants, can push it down for reasons unrelated to demand. Year-on-year growth removes the slow drift but not sudden changes.
  - Google changed its data collection in 2016 and on 1 January 2022, and possibly in early 2024.
  - A held-out quarter whose year-earlier comparison crosses such a change is scored as normal and flagged.
- **Sell-in versus sell-through.** IDC counts PCs shipped into stores, not PCs bought by consumers, and so does Logitech's revenue. Both can swing with retailer stocking, for example ahead of tariffs or price rises.

## Forward test (proposed addition)

The same rule, unchanged, is applied to each new quarter as Logitech reports it, starting with FY2027 Q3 (October to December 2026, reported around late January 2027).

- **Separate code:** `backtest2.py` covers only the 14-quarter test, and its Trends files end in October 2026. The forward test runs from a separate script, using the same rule and the same IDC source rules. That script and its own Trends download rule are committed and pushed before the first forward prediction (FY2027 Q3).
- **How each quarter is fixed:** its predictions are committed and pushed before Logitech's release.
- **Fully blind:** nobody, Claude included, can know these results in advance.
- **Kept separate:** the results are reported apart from the 14-quarter test and never merged into it.
- **Judged later:** a verdict on the forward test is given after 8 forward quarters (about two years), using the same exact test at 2.5% per predictor.

## Order of work, once approved

1. Mark this file approved and commit it with the scoring code. Tag the commit `phase9-prereg` and push it.
2. Collect the predictors for every quarter from FY2016 Q1 to FY2027 Q2: IDC's first prints with their sources, and the owner's three Trends downloads.
3. With the pinned code, compute the 14 predictions, the pass-mark table, the training description and b. Commit them with the predictor files and tag `phase9-predictions`, then push.
   - Both predictors are scored whatever the training description shows. Neither is ever dropped.
4. Only then load Logitech's revenue for FY2024 Q1 to FY2027 Q2 from Quartr (two independent readers), commit it separately, and score.
5. **The scoring code refuses to run unless:**
   - both tags exist and the copies on GitHub match;
   - the held-out revenue file was first committed after `phase9-predictions`;
   - no predictor file has changed since that tag;
   - the predictions it recomputes from the pinned files equal the committed ones.
6. **Proof of timing:** the report gives the times GitHub recorded the two tags being created, taken from GitHub's event log. GitHub keeps that log for about 90 days, and reading it needs the GitHub CLI (`gh`) or a token, because the repository is private. If neither is available, the report says so plainly and gives only the commit times, which are not outside proof.
7. **Reporting:** all 14 quarters are reported, misses included, in the same form as the first test.

## What needs the owner

1. **Approval of this plan, including the two predictors.** If you would rather use a different market series, name it before seeing anything else.
2. **Who collects IDC's figures.** IDC's terms forbid "systematically extracting data … using automated means", and the project already treats an agent-driven browser as automated (ASSUMPTIONS.md A3). Two ways to stay within that:
   - **(a) You save the pages by hand, and Claude reads the saved files.** You open and save IDC's preliminary release for each quarter. At least the 15 quarters the test needs (calendar Q1 2023 to Q3 2026), or 46 if the training description should include IDC (calendar Q2 2015 onward). Claude then reads only the saved files. This is the safest.
   - **(b) You explicitly approve Claude reading IDC's public releases.** Claude would open them one at a time in the browser pane, up to 46 pages. That is arguably within the terms for a personal, non-commercial project, but it is your call.
3. **Three Google Trends downloads,** on three different days, from the page above. Before the first one, check only that the topic loads and has a download button. Don't look at the chart after March 2023 or compare it with Logitech.
4. **Whether to add the forward test.**
