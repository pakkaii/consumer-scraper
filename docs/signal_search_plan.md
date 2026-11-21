# Plan: searching for more signals and testing combinations with the reviews

Status: proposal, 21 Nov 2026. Nothing here has been collected or tested. The long list of candidates is in `docs/signal_catalogue.md`.

## 1. What we can and cannot learn

The idea is a ladder of tests: reviews alone, then reviews plus one other signal, then small combinations. Three facts limit what the ladder can prove.

1. **The Logitech quarters with review data are used up.** The reviews cover 31 quarters (FY2016Q2 to FY2023Q4). We designed the first rule on 23 of them and scored the other 8 (3 of 8). Any new test on those quarters is a second look at data we have already seen, so it can describe but not confirm.
2. **The reviews stop in September 2023.** The scouts found no free review source that continues past that date with dated history. So "reviews plus X" cannot be scored on the 14 sealed quarters (FY2024Q1 to FY2027Q2).
3. **Many candidates against few quarters guarantees a lucky winner.** With about 230 candidates, each convertible into a call several ways, the best one will look good by chance alone. With 31 quarters, "does adding X to reviews help" rests on the handful of quarters where the two versions disagree.

So every result gets one of three labels, fixed in advance:

| Label | Quarters | What it can claim |
|---|---|---|
| Exploratory | Logitech through FY2023Q4 | Description only. No pass or fail. |
| Confirmatory, sealed | Logitech FY2024Q1 to FY2027Q2, rules registered before the revenue is loaded | A real test, usable once, for signals that do not need reviews. |
| Confirmatory, new data | Other companies whose revenue we have never loaded, and quarters not yet reported | The only place "reviews add something" can be tested. |

## 2. The search process

The search is exhaustive at the catalogue stage and strict at the testing stage.

**Step 1: catalogue (done for the first pass).** Six families were scouted: search and attention, retail shelf, web and app usage, supply chain and peers, macro statistics, company-own and market data. Result: 176 candidates, 72 rated strong or worth trying, plus about 50 additions from a completeness check.

**Step 2: fill the gaps the check found.** Four areas are thin and get their own scouting round:
- Business demand for video-conferencing gear (resellers such as CDW and Bechtle, rivals, certified-hardware lists).
- Asia retail (Japan's BCN Ranking and kakaku.com, Korea's Danawa, China).
- Continental Europe retail (Germany's HEMIX index, price-comparison sites, Amazon FR/IT/ES best-seller pages in the Wayback Machine).
- Product lines with no signal: tablet accessories, streaming gear, sim racing.

**Step 3: one row per source in a registry.** Before any data is joined to revenue, each candidate gets a registry row with fixed fields: mechanism and expected sign, first quarter covered, publication lag, whether the value is as first published / reconstructable / today's view of the past, whether it continues past 2023, whether it exists for other companies. The registry is committed first and is the count of everything we tried.

**Step 4: shortlist on those fields only, never on performance.** A candidate is backtested only if it has a stated mechanism, covers the whole window from mid-2015, and is a true point-in-time source. At most two per family. Everything else goes on a forward-only list (step 6).

**Step 5: new candidates later.** Anyone can add a signal at any time, but it enters through the registry before its data is looked at.

**Step 6: start dated snapshots now.** Sources with no history (Best Buy listings, Homebrew install counts, app rating counts, price-comparison ranks, Logitech's shop) can only become signals for future quarters if we start saving them. A small scheduled job saves a dated copy each week.

## 3. Proposed shortlist

Chosen on the step 4 criteria. "Panel" means the signal also exists for other companies.

| Family | Signal | Why it qualifies | Source | Panel |
|---|---|---|---|---|
| Reviews | Tone score (have) | The signal under test | Existing | Yes, with new scoring |
| Retail | Logitech's share of all Electronics reviews per quarter | Review count is a sales proxy; the share cancels Amazon's own growth | Existing review dataset, ends Sep 2023 | Yes |
| Attention | Wikipedia pageviews of the company and product articles | Starts July 2015, exactly our window; counts are never revised; free API | Wikimedia API | Yes |
| Attention | Google Trends, Logitech topic (in progress) | Already registered in the second test | Hand downloads | Yes |
| Industry | IDC PC shipment growth (have) | Already registered in the second test | IDC releases | No (common to all) |
| Industry | Taiwan suppliers' monthly revenue | Published by the 10th of each month, before Logitech reports | Taiwan exchange files from 2013 | Partly |
| Macro | US electronics-store retail sales, first-published values | First prints are recoverable from the St. Louis Fed's vintage archive | ALFRED, series RSEAS | No |
| Macro | Exchange rates over the quarter | A large share of sales is outside the US and is reported in dollars; rates are never revised | ECB daily rates | Yes |
| Company | Prior quarter's inventory and receivables | Filed dates make it exactly point-in-time | SEC XBRL API | Yes |
| Baselines | Guidance (have), share-price momentum, same-as-last-quarter, comps | Free forecasts every signal must beat | Existing, Yahoo | Yes |
| Control | Placebo series (pageviews of unrelated products) | Shows how often noise "works" through the same pipeline | Wikimedia API | Yes |

Forward-only or second tier (good ideas that fail a criterion): Cisco Umbrella rank of Logitech's software-update hosts (starts 2017), Reddit post volume (archive breaks in 2023), Amazon best-seller pages in the Wayback Machine (patchy coverage), Keepa sales-rank history (paid), US import data and ImportYeti (revised, no vintages), job postings, FCC filings, Twitch and Steam activity.

Supplier names, product terms and peer companies are admitted by a dated rule (named in a filing or press release before the quarter), not picked by hand, because hand-picking uses hindsight.

## 4. Rules that apply to every signal

1. **One recipe.** Quarter average, then year-over-year change, then "faster" if that change is higher than last quarter's. Identical for every signal. The expected sign is written in the registry beforehand. No thresholds, no tuning.
2. **One cut-off.** Each quarter has a fixed cut-off date before the results release. One function builds every signal and drops anything published after the cut-off.
3. **Provenance.** Each value records its period, publication date, download date, vintage type, source link and file hash. Raw files are committed before signals; signals before scoring.
4. **Revenue is kept apart.** Signal code cannot read the revenue file. Collection is done by code or by two independent readings, since the model doing the work already knows how these years turned out.
5. **No fitted weights.** Combinations are a majority vote with one signal per family; ties fall back to the baseline's call.
6. **Everything tried is logged** and reported, including the signals that did nothing.

## 5. The tests

**Stage A: exploratory, Logitech through FY2023Q4.** Labelled as description.
- A0. Free baselines only. The best one is frozen as the benchmark; a coin flip is not the benchmark.
- A1. Reviews alone against the benchmark.
- A2. Each shortlisted signal alone against the benchmark.
- A3. Reviews plus each signal: a table of the quarters where adding the signal changed the call, and whether the change was right.
- A4. One combination, with members chosen by family, not by score.
- Each result is shown three ways: before the pandemic, pandemic years, all quarters.
- The chance yardstick slides each signal against revenue by every possible offset (this keeps the signal's smoothness), and a "best of N" version asks how good the best of all our tries would look by luck.

**Stage B: confirmatory on the sealed 14 quarters, signals without reviews.**
- The registered IDC and Google Trends test is scored first and unchanged.
- Extra shortlisted signals can be added as one registered family with a stricter, family-wide pass mark, but only if registered before the FY2024+ revenue is loaded. After that load, these quarters are exploratory for ever.

**Stage C: confirmatory panel, reviews plus signals.**
- Companies are chosen by a mechanical rule (same industry code, listed during the window including ones later delisted, enough reviews in an early period), not by name recognition.
- The Logitech rules are applied unchanged. Their revenue has never been loaded.
- The target is each company's growth relative to the peer average that quarter, because the companies share the same industry shocks and 150 company-quarters are not 150 independent observations.
- This needs Claude tone scoring of other brands' reviews. I will give the review count and plan-usage estimate and wait for your go-ahead before any run over 1,000 reviews.

**Stage D: forward log.** Each quarter's calls are committed before the release. This is slow: telling a 70% signal from a coin flip takes about 37 calls, so the panel is used here too.

## 6. Order of work

| Step | Work | Depends on |
|---|---|---|
| 1 | Registry, cut-off calendar, provenance fields, as-of function, revenue firewall | Nothing |
| 2 | Decide whether extra signals join the sealed test (section 7) | Your decision |
| 3 | Collect the shortlist: Wikipedia, review share, exchange rates, SEC balance sheet, retail-sales first prints, Taiwan suppliers | Step 1 |
| 4 | Gap scouting round (business, Asia, Europe) and start the weekly snapshot job | Nothing |
| 5 | Register and tag the rules for stages A and B | Steps 2 and 3 |
| 6 | Google Trends downloads 2 and 3, fix predictions, load sealed revenue, score stage B | Your downloads, step 5 |
| 7 | Run stage A | Step 5 |
| 8 | Panel: choose companies by rule, register, score reviews, load revenue, test | Your go-ahead on usage |
| 9 | Report all results, including nulls | All |

## 7. Decision needed

The sealed 14 quarters can be opened once. Two options:

- **Hold the opening** until the non-review shortlist (Wikipedia, exchange rates, SEC balance sheet, retail sales, Taiwan suppliers) is collected and registered as a second family. The IDC and Trends test stays exactly as registered. Cost: the second test's result is delayed by the collection time, and the extra family needs a near-perfect score to pass because five more signals share the 14 quarters.
- **Open as planned** after the third Trends download. The new signals can then only ever be exploratory on Logitech, and confirmation rests on the panel and the forward log.
