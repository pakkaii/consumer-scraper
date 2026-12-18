# Do Amazon reviews predict sales?

**A pre-registered test of whether the mood of Amazon customer reviews tells you how a company's next quarter will go.**
171,000 reviews scored by a language model · 13 companies · 3 locked-in tests · 200 follow-up explorations · $9.41 in model costs.

![Python 3.12](https://img.shields.io/badge/python-3.12-257de0)
![tests](https://img.shields.io/badge/tests-186%20passing-257de0)
![pre-registered](https://img.shields.io/badge/tests%20pre--registered-3-257de0)
![result](https://img.shields.io/badge/result-no%20signal-f47230)

![Scoreboard: no test beat chance](docs/figures/01_scoreboard.png)

## The answer in four lines

- **No.** Across three formal tests, no review signal predicted sales better than chance, not for Logitech on its own and not across 12 other consumer-product companies.
- **Star ratings fared no better than the language model's reading of the text.** Using every review instead of a sample did not help either.
- **200 more ways of looking** (other delays, streaks, share prices) found nothing that survives the correction for trying so many versions (120 against sales, 80 against share prices).
- **The one steady pattern runs backwards:** when a company's sales boom, its reviews get slightly *worse*. Reviews seem to react to sales, not foretell them.

The one lead worth keeping is not about reviews at all: worldwide PC shipments called whether Logitech's growth would speed up or slow down in 11 of 14 held-out quarters, which is suggestive but not proof (a 9.5% chance of luck against a 2.5% bar).

---

## Contents

1. [The question](#the-question)
2. [The data](#the-data)
3. [The method](#the-method)
4. [Test 1: Logitech](#test-1--logitech-review-tone-vs-revenue-growth)
5. [Test 2: free market data](#test-2--pc-shipments-and-google-searches)
6. [Test 3: twelve companies](#test-3--twelve-companies-ranked-against-each-other)
7. [Explorations](#explorations-200-more-ways-to-look)
8. [What we learned](#what-we-learned)
9. [How the tests were kept honest](#how-the-tests-were-kept-honest)
10. [Reproduce it](#reproduce-it)
11. [Repository map](#repository-map)

The full write-up, with every number and caveat, is in **[docs/REPORT.md](docs/REPORT.md)**.

## The question

Investors sometimes treat online reviews as a window into a company before it reports: if customers sound happier this quarter, perhaps sales are doing better than people think. This project turns that idea into a number and tests it the strict way, by writing the rule down and locking it on GitHub *before* looking at the sales figures it is meant to predict.

## The data

| | |
|---|---|
| **Reviews** | [Amazon Reviews 2023](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023) (McAuley Lab, Hou et al. 2024): about 85 million reviews scanned in five categories, Amazon US, to September 2023 |
| **Logitech** | 509,848 reviews of 3,659 products, April 2014 to September 2023 |
| **12 more companies** | 1,513,131 reviews of 20,109 products: Turtle Beach, GoPro, Garmin, Nintendo, Pilot, Brother, Nikon, Spigen, Koss, Roku, Fitbit, Arlo |
| **Sales** | Original quarterly filings (SEC, Korean exchange, company investor pages, via Quartr where possible), each figure read twice by two separate Claude agents working independently |
| **Market data** | IDC's first-printed PC shipment figures, three Google Trends downloads, daily share prices |

![Review coverage](docs/figures/02_review_coverage.png)

## The method

```mermaid
flowchart LR
    A["Amazon Reviews 2023<br/>~85M reviews"] --> B["Product lists<br/>brand + store rules,<br/>committed before scoring"]
    B --> C["Even sample per quarter<br/>random-like pick by<br/>hashed review ID"]
    C --> D["Language model scores tone<br/>-5 to +5, plus a<br/>seller-or-shipping flag"]
    D --> E["Quarterly signal<br/>this quarter's tone minus<br/>the previous four quarters'"]
    F["Company filings<br/>read twice, independently"] --> G["Outcome<br/>sales growth, or its<br/>pick-up on last quarter"]
    E --> H{"Pre-registered test<br/>rules and code tagged<br/>on GitHub first"}
    G --> H
    H --> I["Verdict against a<br/>shuffle test"]
```

**Scoring the reviews.** Each review's title and text (first 4,000 characters) went to a decision model locked to one fixed version, TypeSafe's Jev (`jev-1.14.0`), with a fixed three-question [rubric](rubric.md): how happy is the customer (nine levels from *furious* to *delighted*, stretched to −5…+5), what is the review mostly about, and is it only about the seller or delivery. The model never saw the star rating, yet its tone score lines up with the stars while still separating, say, a grudging 4-star review from a glowing one. Claude re-scored 200 reviews blind as a cross-check: the two agreed on the side of zero 100% of the time, with a correlation of 0.98.

![Tone by star rating](docs/figures/03_tone_by_stars.png)

**The signal.** For each quarter: the average tone of that quarter's sample, minus the average of the previous four quarters. Positive means customers sound happier than they recently did.

**Judging luck.** Every test asks how often a result at least this good would appear if the reviews had nothing to do with sales, by shuffling the outcomes many times (or counting every arrangement exactly). A test passes only if that chance is below its pre-set mark: 5%, 2.5% or 2%, stricter when more than one signal is tried.

## Test 1 — Logitech: review tone vs revenue growth

*Rule ([rules.md](rules.md)), tagged `phase7-prereg` on 20 Nov 2026 before any held-out revenue was loaded:* if the tone signal is above −0.097, predict that revenue grew more than 9.06% on a year earlier. Both thresholds are medians from 24 training quarters. 72,000 reviews were scored (2,000 per quarter).

**Result: 3 of 8 held-out quarters right (FY2022–FY2023), a 75% chance of luck. Does not pass.** *Held out* means kept aside and unseen while the rule was set; Logitech's fiscal year runs April to March. The signal said "above" six times as Logitech's post-pandemic slump set in; growth was above the threshold only once. A free forecast, "same as last quarter", got 7 of 8.

![Test 1](docs/figures/04_test1_logitech.png)

## Test 2 — PC shipments and Google searches

Revenue growth is sticky, so test 2 asked the harder question: will growth **speed up or slow down** compared with last quarter? Two free, public predictors that come out before Logitech reports were locked in ([rules2.md](rules2.md)): IDC's (a market-research firm's) first-printed worldwide PC shipment growth, and search interest in Logitech from three separate Google Trends downloads. Predictions were tagged `phase9-predictions` before the 14 held-out quarters' revenue was loaded.

**Result: PC shipments 11 of 14 (9.5% chance of luck), Google searches 8 of 14 (50%). The pass mark was 2.5%. Does not pass.** PC shipments did beat every free forecast (the best managed 9 of 14) and called both quarters that came after Claude's knowledge cut-off, but 14 quarters is too few to be sure.

![Test 2](docs/figures/05_test2_scorecard.png)

## Test 3 — twelve companies, ranked against each other

One company gives too few quarters to settle anything, so test 3 ([rules3.md](rules3.md)) pooled 12 companies chosen by a fixed filter (listed, a sales line matching the reviewed products, at least 16 quarters with 500+ reviews). Each quarter, the companies were **ranked against each other**: did the ones whose reviews improved most also see their sales growth pick up most? Ranking within the quarter cancels shocks that hit everyone at once, such as the pandemic. Two signals were tested: tone from 250 sampled reviews per company-quarter (99,000 in all), and the average star rating of *every* review.

**Result: tone +0.009 average correlation (42% chance of luck), stars −0.067 (89%), against a 2% pass mark. Neither passes.** A correlation runs from −1 (opposite) through 0 (no link) to +1 (perfect match). Neither does better after removing what two simple forecasts already predict (−0.044 and −0.122).

![Test 3 null distribution](docs/figures/06_test3_null.png)

The signals were locked on GitHub (`phase10-signals`) before any sales figure was loaded. Then two readers who never saw the signals (separate Claude agents) pulled 360 company-quarters from the filings: they agreed on 358, and the other two (a Spigen subtraction) were settled against the documents.

![Per-company links](docs/figures/07_test3_companies.png)

<p align="center"><img src="docs/figures/08_test3_rank_cloud.png" alt="Rank cloud" width="560"></p>

## Explorations: 200 more ways to look

After the tests, at the owner's request, we tried other delays (reviews from up to four quarters before the sales to one quarter after), other readings (two quarters of falling tone in a row, change on a year earlier, and more), and share prices instead of sales. These are explorations, not tests, so each one is judged by the **corrected** chance of luck: how often the *best* of all the versions tried would look this good by chance.

![Explorations](docs/figures/09_explorations.png)

- **Sales, 120 versions:** best corrected chance 6.8%. The owner's idea, two quarters of falling tone then a worse quarter, shows nothing (49% of next quarters fell below the median, against 50% by chance).
- **Share prices, 80 versions, 10 companies:** best corrected chance 79%. This quarter's reviews against next quarter's share return relative to the market: −0.016.
- **The red band** in the middle panel is the backwards pattern: worse reviews when sales are booming, about as strong when the reviews come *after* the sales.

## What we learned

1. **A hit rate means nothing without its base rate.** "3 of 8" sounds poor and "11 of 14" sounds strong, but the honest question is how often luck gets there. Every result here is reported against that.
2. **Free forecasts are a high bar.** "Same as last quarter" got 7 of 8 in the first test. A signal has to beat what you already know, not just beat a coin.
3. **Reviews look like an echo, not a forecast.** Logitech's tone fell sharply as the pandemic boom began and peaked just before the slump, the opposite of a forecast, and across companies booms come with slightly worse reviews. The likeliest reason is who is buying: more first-time buyers, stock-outs and launch problems.
4. **Looking many times guarantees something looks good.** 24 of the 120 sales versions had an uncorrected chance under 5%. None survived the correction.
5. **A null result is still a result, within limits.** The tests would usually find a strong link (50–91% of the time for tone, 97–100% for stars) and would probably miss a weak one, the size some published studies report. The sales figures were often worldwide while the reviews are Amazon US only.

## How the tests were kept honest

| Safeguard | What it did |
|---|---|
| **Pre-registration** | Each test's rules and code were committed and tagged on GitHub before the outcomes were loaded: `phase7-prereg`, `phase9-prereg`, `phase9-predictions`, `phase10-prereg`, `phase10-signals` |
| **Code that refuses to cheat** | Scoring refuses to run unless the tags match GitHub, no pinned file has changed, and the outcome file was first committed after the lock |
| **Two independent readers** | In all three tests every sales figure was read twice, by separate Claude agents, from the original filings, with disagreements settled against the documents |
| **Nothing fitted to outcomes** | Tests 2 and 3 fit nothing; test 1's two thresholds come only from training quarters |
| **Every miss reported** | All quarters and companies are reported, including the ones that look bad |
| **A fixed spending cap** | Every model call is checked against per-run and project caps before it is sent and logged in a ledger: 171,061 calls, $9.41 of a $10.00 cap |
| **Stated in advance** | Each rules file lists its own weaknesses, including that the tests are not fully blind |

![Spend](docs/figures/10_spend.png)

## Reproduce it

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/), and the dataset files (see the [run-book](docs/RUNBOOK.md)). The results and every figure except the tone-by-stars chart rebuild from the committed files; that chart also needs the local, git-ignored third-test sample in `data/interim/`, rebuilt from the dataset:

```powershell
uv sync
uv run pytest
uv run python -m tone_signal.backtest3 score      # test 3 (checks the tags on GitHub first)
uv run python -m tone_signal.explore3             # exploration: delays and readings
uv run python -m tone_signal.figures              # every figure in this README
```

Scoring new reviews needs a Vercel AI Gateway key and goes through the spend controls; the [run-book](docs/RUNBOOK.md) has the steps.

## Repository map

| Path | What is there |
|---|---|
| [docs/REPORT.md](docs/REPORT.md) | The full write-up: methods, every result, caveats |
| [rules.md](rules.md), [rules2.md](rules2.md), [rules3.md](rules3.md) | The three pre-registered test plans |
| [rubric.md](rubric.md) | The exact questions the scoring model answered |
| [report.md](report.md) | The first test's own report |
| `docs/phase*_*.md`, `docs/exploration*.md` | Each step's generated report |
| `src/tone_signal/` | The pipeline: catalogue, sampling, scoring with spend controls, signals, the three tests, explorations, figures |
| `tests/` | 186 tests, including the spend caps and the pre-registration checks |
| `data/` | Scores, signals, sales figures, predictors and results (no review text) |
| [ASSUMPTIONS.md](ASSUMPTIONS.md) | Every decision the owner made along the way |

**Data terms.** The review dataset has no licence and was released for research, so this repository is private and contains no review text. Share prices and IDC excerpts are for personal research only.

<sub>Built with Claude Code. Review scoring by TypeSafe's Jev through Vercel AI Gateway.</sub>
