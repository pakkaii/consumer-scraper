# Assumptions and open decisions

Each entry says what is missing or undecided, what I will assume unless told otherwise, and when it needs an answer. Sources are in `docs/phase0_setup.md`.

## Needs your decision

### A1. Jev cannot take an eleven-level Score question
- **Missing:** BUILD_PROMPT.md asks for tone on eleven levels from -5 to +5. Jev accepts at most 10 levels per Score question (TypeSafe's API definition and Vercel's docs agree). Not tested live, because no paid request has been sent.
- **Also relevant:** Jev returns a fractional position between the levels (for example 6.4 on a 0 to 8 scale), and TypeSafe says levels must be described in words, not bare numbers.
- **Assumed:** nine worded levels, from "extremely negative" through "neutral" to "extremely positive". The script converts the position to the -5 to +5 scale by stretching it evenly, and keeps the raw position beside it. All thresholds in BUILD_PROMPT.md (such as the 0.3 drift alarm) then apply as written.
- **Alternative:** nine levels reported as -4 to +4, with the thresholds scaled down to match.
- **Decided 2026-11-18:** you approved the nine-level scale, stretched to -5 to +5.

### A2. The Amazon storefront address (resolved)
- **Missing:** Amazon blocked automated access, so the storefront links come from search listings only.
- **Assumed:** `https://www.amazon.com/stores/Logitech/page/01EFDE77-7D1A-41D7-9EEA-7C2FA22AB12F` is the main store.
- **Update 2026-11-18:** you opened two stores by hand. The Logitech G store is confirmed at the address already in `config.toml` (reached from gaming product B00N1YPXW2). The Ultimate Ears store is `https://www.amazon.com/stores/page/45EF8D61-7F9E-4098-B52C-3D5162F4A9E0` and shows only in-ear monitors, no speakers.
- **Resolved 2026-11-18:** you confirmed the assumed address above is the main Logitech store.

### A2b. Vercel amounts differ from BUILD_PROMPT.md
- **Found:** Vercel's smallest credit purchase was US$20, not US$5, so the balance is US$20.
- **Confirmed by you 2026-11-18:** Auto-reload is off, and the key budget is US$5 with no refresh.
- **Effect:** the US$5 key budget is the tightest limit. The script's own cap, `max_usd_project = 10.00`, is above it, so Vercel would refuse requests (error 402) before the script's project cap is reached. Raise the key budget or lower the cap if you want them to match; only you change either.
- I will ask you to confirm both settings again before the first paid request in Phase 4.

### A2c. How many reviews to score (decided)
- **Found in Phase 4:** scoring all 509,848 reviews would cost about US$20 to US$22, more than the US$5 key budget, the US$10 project cap and the US$20 balance.
- **Decided by you 2026-11-19:** score an even sample of 72,000 first (2,000 from each of the 36 full quarters, FY2015Q1 to FY2023Q4, about US$3), then the rest later in batches.
- **How:** `[sample]` in `config.toml` and `src/tone_signal/sample.py`. Raising `per_quarter` only adds reviews, so nothing already scored is wasted.
- **Left out for now:** FY2024Q1 (4,247 reviews, thin) and FY2024Q2 (1,078, partial). The test does not use them.
- **Vercel's figure for the 10-review test:** the usage page showed US$0 (you, 2026-11-19); ours is US$0.000474. The amount is too small for the page to display, so the two cannot be compared as a ratio yet. Vercel's per-request cost figures in the replies matched ours exactly. The estimate is left unadjusted (ratio 1.0) until a stage is large enough to show on the page.

- **Vercel's figure after the 1,000 stage:** the AI Gateway page showed 7 cents (you, 2026-11-19); the ledger says US$0.0676 over 1,220 requests. The page rounds to the cent, so the true gap is somewhere between 0% and about 11%, inside the 20% limit. The estimate stays unadjusted (ratio 1.0). The comparison will be much tighter after the full run, at about US$3.98.
- **Run caps raised 2026-11-19 at your request:** `max_calls_per_run` 1,000 to 75,000 and `max_usd_per_run` US$1.00 to US$4.50, so the remaining 70,790 reviews can run in one go. `max_usd_project` stays US$10.00.

### A2d. Reason tags (decided)
- **Decided by you 2026-11-19:** add durability, software or connectivity, design or comfort, and performance to the four starting tags. "Defect" now means a fault with no sign the unit worked properly first.
- **Wording:** the eight descriptions were checked against the first 200 sample reviews before any paid request. The checks found pairs of tags that both fitted the same review (for example lag: defect or connectivity; "lasts": lifespan or battery charge; "great for the price"). Each description now says what it leaves to its neighbour. None of this has been measured on Jev yet; the 200-review stage and the comparison with Claude are the test.
- **Rubric version:** `v1-` plus a hash of the question wording. The 10 Phase 4 test rows in `data/scores.csv` carry the old version `draft2-3ba2bcc6`.
- **Rule for anything that reads `scores.csv`:** it is append-only and can hold several rows per review (one per rubric version). Use only rows whose model and rubric version match the current ones, one row per review key.

### A2e. Where Jev and Claude disagree (decided)
- **Found:** on the 200-review stage Jev and Claude gave the same reason tag on 81% and tone correlated 0.98 (`docs/phase5_agreement.md`).
- **Decided by you 2026-11-19:** "stick with Claude's output for now" on the disagreements.
- **How I have read that (say if you meant something else):** Claude's answer is the reference where the two differ, and the rubric stays as it is, with no rewording to chase the 19%. The quarterly signal still uses Jev's scores for every review, including these 200, so that all quarters are measured by the same instrument. Claude's answers are kept in `data/claude_scores.csv`.

### A2f. The full scoring run (done) and what the low-confidence check found
- **Done 2026-11-20:** all 72,000 sample reviews are scored. 72,011 requests in all, one failed (a server error) and succeeded on retry. Ledger total US$3.981763, matching Vercel's per-request figures exactly. Vercel's usage-page figure after the full run is still to come from you.
- **Found:** Claude scored the 100 reviews Jev was least sure of on tone (confidence 0.00 to 0.13), twice, without seeing Jev's answers or the stars. Jev and Claude were within one tone level on 25% of them (96% on ordinary reviews). Claude agreed with itself on 91%, and sat closer to the star ratings than Jev did. Jev pulls its uncertain tones towards the middle of the scale (`docs/phase5_scoring.md`).
- **Size:** 1,225 of the 72,000 tones (1.7%) have confidence below 0.5, between 23 and 47 in each quarter, so the effect on a quarter's mean tone is small and roughly even across quarters.
- **Assumed for Phase 6 unless you say otherwise:** every scored review counts equally in the quarter mean. The alternatives are to drop tones below a confidence cut-off, or to replace them with Claude's score. Either must be chosen before the held-out quarters are loaded in Phase 7. **Confirmed by you for Phase 6 ("Yes, start Phase 6"); binding for the test since you approved rules.md on 20 Nov 2026.**
- **Not checked:** the lowest-confidence reason tags. Reason tags were checked on the 200 ordinary reviews only (81% agreement).

### A2g. The check set (done)
- `data/check_set.csv` holds 50 reviews, 10 from each star rating, lowest review keys first, with Jev's scores from the full run as the baseline. It is written once and never changed.
- **Limit:** a move in its mean tone catches the model reading everything as happier or unhappier, but not the scale stretching or squeezing, because the two ends cancel in a star-balanced set. When the weekly update is built (Phase 8, on hold) it should also report the mean change per review, ignoring direction.

### A2h. Amazon's automatic review titles change the mix of reviews (found in Phase 6)
- **Found:** from about July 2014 to late 2018 Amazon titled a review "Five Stars" (or Four, Three...) when the reviewer left the title blank. About 25-30% of each quarter's sampled reviews from FY2015Q2 to FY2019Q1 carry such a title, and almost none after FY2019Q3. They are short, happier than the rest, and mostly tagged "other".
- **Effect:** the "other" share steps up at FY2015Q2, and the end of the titles falls inside the period that will be used to build the Phase 7 rule (it can move the signals from about FY2019Q2 to FY2020Q2). The held-out quarters (FY2022, FY2023) come after it.
- **Not changed:** the signal is computed as the brief defines it. `data/signal.csv` also carries each quarter's mean star rating and auto-titled share, so the Phase 7 proposal can show whether a tone move is matched by the stars. How to treat this period is a choice for the rules.md proposal.

### A2i. Phase 6 details
- Sparse means fewer than 100 scored reviews, as the brief says (seller-only reviews count). No quarter is sparse: all have 2,000.
- Standard errors treat each quarter's 2,000 reviews as a sample from all the reviews customers could have written, so they leave out the correction for sampling a large share of a fixed set. That makes them slightly wider (5-11%) than a "redraw from this dataset" error would be.
- No scraped reviews exist, so the counts chart marks where they would start (1 July 2023) instead of a real switch of source.

### A3. Scraping Amazon while signed in is against Amazon's site terms
- **Found:** Amazon's Conditions of Use (version dated 14 August 2026, read from an archive.org copy saved 3 November 2026 because the live page blocks automated reading) exclude "any use of data mining, robots, or similar data gathering and extraction tools". Amazon also shows a block page to automated agents.
- **Risk:** Phase 3 runs in a browser signed in to your personal account, so a restriction or closure would fall on that account.
- **Assumed:** you still want Phase 3 as written. The scraper will stop at any CAPTCHA, sign-in challenge or block page and will never try to get past one.
- **Needed by:** Phase 3. Say so earlier if you would rather use a separate Amazon account or drop the recent-review collection.

- **Outcome 2026-11-18:** the storefront collector got error 429 on its first page, signed out. A one-page signed-in test then ended with amazon.com temporarily locking your account at sign-in. The program-driven browser route is closed. I will not build Phase 3 on it or try to disguise the browser.
- **Outcome 2026-11-21:** you asked to try the browser pane with your personal account. Before any sign-in, the first review page (product B00N1YPXW2) returned Amazon's block page: "Access restricted. Continued access by an unauthorized AI agent violates Amazon's Conditions of Use". I stopped there and did not press Continue. Claude reading Amazon pages in a browser is closed as well; only pages you open and save yourself, or a paid data service, remain.
- **Decided by you 2026-11-18:** run the study on historical data only (Phases 2, 4, 5, 6, 7). If the signal works, look for a source of recent reviews afterwards and apply the findings to it. Phases 3 and 8 are on hold, and the storefront half of Phase 1 is a recorded gap.

### A4. The dataset is thin from April 2023, three months before the scraper starts
- **Found:** the dataset's monthly Electronics count falls from about 420,000 in early 2023 to 257,000 in April and 3,800 in September. BUILD_PROMPT.md starts the scraper at July 2023.
- **Effect:** April to June 2023 would rest on a shrinking sample, and the July to September overlap used to measure scraper coverage is small.
- **Assumed:** keep July 2023 as written and report how many Logitech reviews the overlap contains.
- **Alternative:** start the scraper at January 2023 for a larger overlap.
- **Needed by:** Phase 3.

### A5. SEC asks for a contact name and email in each request
- **Missing:** a contact string. SEC returns an error to scripts that do not identify themselves.
- **Decided (20 Nov 2026):** the owner asked to use their Quartr connection instead, so no SEC contact string is needed and no email is sent anywhere.
- **What Quartr has for Logitech (checked with pre-holdout dates only):** standardized quarterly revenue from the FY2018 Q1 report (July 2017) on, each linked to its filing; before that only the FY2016 and FY2017 annual reports (10-K). Those annual reports carry a table of quarterly revenue for the year and the year before, which fills FY2015 Q1 to FY2017 Q4. Read and checked in Phase 7 (A20). Quartr's date filter works on the report date, so the training pull can stop before the first held-out report (FY2022 Q1, July 2021).
- **Gaps:** no earnings releases, call transcripts or guidance before mid-2017, and no share prices. The unscored guidance and share-price charts would start at FY2018 unless another source fills in, and prices need a separate free source.

## Assumed unless you object

### A6. Phase 0's "one test request" is a free balance lookup
The spend controls must exist before the first Jev request, and they are built in Phase 4. So the Phase 0 test checks the key against Vercel's balance and availability lookups, for which Vercel's docs list no charge. The first real Jev request is the single review in Phase 4. Before that request I will ask you again to confirm that auto top-up is off and the key budget is set.

### A7. Pinned model and the Decision address
Scoring uses `typesafe-ai/jev-1.14.0` at `https://ai-gateway.vercel.sh/v1/decisions`, the address Vercel recommends for new code. On that address the review is called `input` (your "state") and the yes/no question type is called `predicate` (TypeSafe's "Noul").

The yes/no answer comes back as a probability of "yes", with no separate confidence. I will store that probability, and treat its distance from 50% as the confidence for the seller-or-shipping flag. Score and choice answers carry their own confidence when Jev returns one. To be checked against the first live response in Phase 4.

### A8. The 50-review check set is kept even though the version is pinned
BUILD_PROMPT.md requires it only if the gateway refuses a pinned version. It costs a fraction of a cent a week and Phase 8 lists it, so it stays.

### A9. Reviews are bucketed by the real Friday quarter ends
Revenue is reported for the period ending on the Friday (generally 13 weeks), so reviews use the same dates. Two FY2015 dates (27 June and 26 December 2014) are derived, not quoted.

### A10. The study starts at Q1 FY2015 (April 2014)
FY2015 is the earliest year researched so far; FY2016 is the first with every quarter end quoted in a filing. Earlier years can be added after Phase 2 shows the review counts.

**Phase 2 result:** 136,404 reviews fall before April 2014 (43,057 in 2013, 20,972 in 2012, 16,673 in 2011). Adding FY2012 to FY2014 would give 12 more quarters. It needs those years' quarter-end dates from the 10-K filings. Not done.

**Phase 7 (settled 20 Nov 2026 when you approved rules.md): train on the 24 quarters FY2016 Q1 to FY2021 Q4.** Adding the reviews from before April 2014 would not add training quarters to the test. Quartr's earliest Logitech filing with quarterly revenue is the FY2016 10-K, which reaches back only to FY2015, so growth before FY2016 Q1 cannot be measured from Quartr. Using those quarters would need SEC EDGAR (A5).

### A11. Dataset terms: keep the repository private
The dataset has no licence and Amazon's terms do not allow redistribution, so the repository should never be made public.

**`data/reviews.csv` is not stored in git.** This departs from BUILD_PROMPT.md, which lists the CSV files in the repository. The file is 250 MB and GitHub refuses files over 100 MB; it also holds the full review text. It stays on this computer only. `data/review_counts_by_quarter.csv` is the committed summary. To rebuild the file on another computer, run the Phase 1 commands in the README and then `uv run python -m tone_signal.historical`. The review key is a hash (a scrambled fingerprint that cannot be turned back into the original) of user ID, ASIN and timestamp, so raw reviewer IDs are not stored. The raw files repeat some rows with the same three values; those collapse into one review, and Phase 2 reports how many.

### A12. Catalogue rules, for approval in Phase 1
- **Brands:** `config.toml` lists ten brand names with the date each joined Logitech. Reviews of a brand before that date are left out, because the revenue was not Logitech's. The Ultimate Ears date (1 September 2008) is assumed; only the announcement date was found.
- **Jaybird:** Logitech decided to discontinue it in late 2021, but no end-of-sales date was found, so no cut-off is applied yet.
- **Streamlabs** is left out because it is software.
- **Renewed listings** are left out. They are real Logitech products, but refurbished units resold by others add nothing to Logitech's revenue.
- **Third-party accessories** titled "for Logitech" or "Compatible with Logitech" are left out.
- **Dataset categories:** Electronics, Video_Games, Office_Products, Cell_Phones_and_Accessories and Musical_Instruments, about 15 GB of downloads. PC peripherals sit in Electronics (there is no Computers file); the others cover gaming gear, office keyboards and mice, tablet and phone accessories, and microphones. Phase 1 reports how many Logitech products each one holds, so an empty one can be dropped.

### A12b. How a product is recognised (Phase 1)
- A dataset product is kept when its store name is one of the company's stores **and** its title names one of the company's brands. Where the title has no brand at all, it is kept if the brand field agrees with the store.
- The brand shown in `products.csv` is the one in the title, because the store field is wrong on some old listings (for example Logitech mice filed under "Jaybird").
- Saitek products listed under the "Mad Catz" store are kept, because Mad Catz owned Saitek before Logitech. Their reviews before 15 September 2016 are still left out by the ownership date.
- Left out, and listed in `data/products_excluded.csv`: genuine products sold only under a reseller's store name (about 60 found by the audit, mostly retailer bundles), and loose spare parts resold by parts sellers.
- An independent audit of all 3,733 first-draft rows and all 4,277 non-renewed exclusions led to these rules. The rules were not re-audited after the change.

### A12c. Conventions in products.csv and reviews.csv (Phases 1 and 2)
- **Extra columns.** `products.csv` adds brand, store, dataset_file and dataset_reviews to the columns in BUILD_PROMPT.md. `reviews.csv` adds fiscal_quarter and brand.
- **Product URL** is built as `https://www.amazon.com/dp/<parent ASIN>` and has not been opened.
- **Variant ASINs** are only those seen in the dataset's reviews. A blank cell means none was seen, not that the product has no variants.
- **Counts and dates in products.csv** cover the whole dataset back to 1999, before the study window and ownership dates are applied.
- **Review dates** are the UTC calendar date of the timestamp. A review posted on a US evening is dated the next day, which can move it across a quarter end.
- **Source URL** is the dataset file the review came from. The dataset has no link to the individual review.
- **Text cleaning.** HTML line breaks and codes are converted, and Amazon's video and product placeholders are removed. Nothing else is changed.
- **Title-only reviews** (259) are kept; Jev will be sent title and text together.
- **Not removed:** about 2,200 Spanish reviews (0.4%, rising to about 1% of reviews from 2021), and 52 reviews whose text repeats another review of the same product.
- **Thin end of the dataset.** FY2024Q1 (4,247 reviews) and FY2024Q2 (1,078, partial) are flagged and will be left out of the test. The usable range is 36 quarters, FY2015Q1 to FY2023Q4.

### A13. Share prices and index
Daily prices come from Yahoo Finance's chart service (no key; Yahoo data is for personal use). The market index is the S&P 500. There is no automatic fallback: Stooq now blocks scripts, Nasdaq Data Link needs a key, and the free FRED service has only one year of S&P 500 history. If Yahoo stops working, the run stops and says so.

### A14. Guidance chart
Logitech withdrew its full-year outlook on 10 April 2025 and has mostly given next-quarter outlooks since. The guidance chart will show full-year changes where they exist and next-quarter outlooks otherwise, labelled as such.

### A15. Weekly cap
`weekly_new_review_cap = 1000` in `config.toml` is my proposal. BUILD_PROMPT.md asks for a cap but gives no number.

### A16. Claude Code command line
The `claude` command is not installed on this computer's command path. It is only needed if Claude has to score more than the 200-review sample from a script. Nothing to do now.

### A17. Vercel's free credit amount
Vercel's pricing docs do not state the amount (a Vercel comparison page and a 2025 blog post say US$5 a month). It does not matter here, because Jev is excluded from the free credit.

### A18. One config file per company
BUILD_PROMPT.md asks for company, marketplace and date range in one config file. `config.toml` holds one company. My proposal for a second company is a second file of the same shape, chosen with a `--config` option on each command. That option does not exist yet; it will be added with the first Phase 1 command.

### A19. Remote repository
The repository is pushed to the private GitHub repository `pakkaii/consumer-scraper`. It must stay private (see A11).

### A20. Phase 7 choices (approved by you on 20 Nov 2026 with rules.md)
- **Training revenue:** `data/financials/revenue.csv` holds FY2015 Q1 to FY2021 Q4. Each figure was read by two independent readers from the 10-K quarterly tables (FY2015 to FY2020) and the FY2021 earnings releases, and the readers agreed on every one. The figures also agree with each other across overlapping filings and with Quartr's standardized numbers (for FY2021 Q4 those cite the same release, so they are not an independent check). The one difference: the FY2018 Q2 release said 634,212 (preliminary), while the 10-Q and both 10-Ks say 632,470, the figure used.
- **Training growth:** uses the latest filed figures. FY2015 was restated to leave out Lifesize, which was discontinued. The new revenue standard (ASC 606) started in FY2019 without restating FY2018, and changes FY2019 quarters by at most 1.3%.
- **The rule:** see rules.md. The training quarters show no link between the signal and growth, so the rule is the project's starting idea tested as it stands. It is not a pattern found in the data.
- **The test has almost no power.** The held-out predictions split six to two, so only one outcome (exactly six quarters above 9.056% and all eight right) can pass a 5% shuffle test.
- **Second score (added 20 Nov 2026 at your request, before approval):** you raised the pandemic distortion of year-over-year growth. The same eight predictions are also scored against two-year growth (the same quarter two years earlier) above its training median of +22.13%, over FY2017 Q1 to FY2021 Q4. Training record: 8 of 20, against 16 of 19 for "same as last quarter". The two-years-earlier figures are FY2020 from `revenue.csv` (10-K tables) and FY2021 as printed in the FY2022 filings. The FY2021 figures stored in `revenue.csv` come from earnings releases, and FY2021 Q4 is the preliminary release figure, with no filing cross-check before the held-out load (Quartr's standardized row cites the same release). They serve only as a cross-check. The verdict rests on the main score alone. The second score never counts as a pass. A two-year change in tone was also tried (8 of 20) and dropped because of tone drift and the end of Amazon's automatic titles.
- **No data after September 2023:** the review dataset ends then (A2c, A4), and the scraper route is closed (A3). A test on post-pandemic quarters (FY2024 on) would need a licensed review dataset.

### A21. Unscored charts: choices made after the held-out results were loaded
These choices apply only to the guidance and share-price charts, which are not scored.
- **Words against numbers:** rules.md does not say what to do when one release gives constant-currency sales growth in words ("high single digits") and the next gives numbers. In that case the chart uses the next measure both releases give (non-GAAP operating income). This happens twice, FY2019 Q1 and FY2021 Q1, and both show as "raised", as the releases themselves say.
- **First release:** FY2018 Q1 shows as "not comparable" because the release before it is not in Quartr.
- **FY2023 Q4:** the release gives only a first-half FY2024 outlook, so FY2024 shows as "none".
- **Timing:** no release prints its own time, so Quartr's event time is used, as rules.md says, which takes it to be the start of the call. For FY2021 Q4, Quartr's time (5:26 p.m.) falls nine hours after the 8:30 a.m. call printed in the release, so it cannot be the call start. The printed call time is used instead, which moves that window a day earlier and turns the move from +2.3% into −3.3%. This was decided after a review caught it.
- **Release dates:** every release carries a US (Newark) date the day before the call and a Swiss (Lausanne) date, which is the call day for some. The US date is used throughout (`us_date` in releases.csv). The window assumes each release came out after the last close before the call.
- **Q4 releases:** shown as "new" for the coming year, as rules.md says, even when they change an outlook given earlier. FY2021 Q4 raised and FY2022 Q4 cut the coming year's outlook. The chart and report say so.
- **Prices:** downloaded with your go-ahead on 20 Nov 2026 from Yahoo Finance's chart endpoint into `data/prices/`.

### A22. Second test (rules2.md): approved 20 Nov 2026
- **Question:** whether worldwide PC shipments (IDC first prints) or Google searches for Logitech tell whether Logitech's year-over-year revenue growth speeds up or slows down. Held out: FY2024 Q1 to FY2027 Q2 (14 quarters).
- **Your choices:** Claude reads IDC's public releases in the browser pane (option b), and the forward test is included.
- **What you need to do:** three Google Trends downloads on three different days, with the settings in rules2.md.
- **Partly blind:** Claude knows roughly how the PC market and Logitech moved up to mid-2026, so only FY2027 Q1 and Q2 and the forward test are fully blind.
- **Push times:** the GitHub CLI (`gh`) is not installed, so GitHub's event log cannot be read for the private repository. Installing and signing in to `gh` before scoring would give outside proof of when the tags were pushed.

### A23. Explorations after the third test (18 Dec 2026)
- **Not tests:** `docs/exploration3.md` (delays and other readings against sales) and `docs/exploration_prices.md` (against share prices) were run after the third test's results were seen, at your request. They change no verdict; anything they suggest needs a fresh test on new data.
- **Share prices:** you approved downloading them with the unofficial `yfinance` library for personal research, knowing Yahoo's terms do not allow automated collection. One request per ticker, no retries; daily closes adjusted for splits and dividends, 2013-12 to 2023-12, in `data/raw/prices/` (git-ignored). Stooq was tried first and answered with a browser check, so it was not used.
- **Missing:** Fitbit (delisted; Yahoo has no data) and Roku (Yahoo returned almost nothing on two requests, so no more were made). Both are left out of the share-price exploration.
- **Index returns** are price returns (no dividends) while the shares are dividend-adjusted, so returns against the home market are slightly flattering to every share. The within-quarter ranking makes this matter little.

## Not confirmed

- Whether the Vercel dashboard offers US$5 as a purchase amount (the purchase interface for scripts accepts whole dollars from 1).
- Whether key budgets are available on the Hobby plan. The docs list no plan restriction.
- Whether the balance lookup is free. The docs list no charge for it and bill only the reporting lookup, which this project does not use.
- Which marketplace the dataset covers. It is never stated; prices in US dollars and amazon.com links point to Amazon US.
