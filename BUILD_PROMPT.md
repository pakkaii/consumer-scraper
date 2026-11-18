# Build prompt: Amazon review tone signal

> \*\*How to use this file.\*\* Fill in the one `\[NEEDED]` line below. Create an empty project folder, save this file in it as `BUILD\_PROMPT.md`, open Claude Code in that folder and say: \*"Read BUILD\_PROMPT.md and build it. Start with Phase 0."\* In a later session, say: \*"Read BUILD\_PROMPT.md and continue from Phase N."\*

\---

Build a research pipeline that turns one company's Amazon US customer reviews into a quarterly tone signal and tests whether that signal leads the company's reported revenue. Work in the phases below and stop after each one for my go-ahead.

## Context

I want to find out whether review tone is a usable early signal for consumer-product companies. I will run this myself and I'm new to scraping and backtesting, so explain your choices in plain language.

The first company is \[Logitech / LOGI]. Keep company, marketplace and date range in one config file, because I plan to add companies and marketplaces later.

I have a Claude Max plan. All Claude work in this project, both building and scoring, must run on that plan through Claude Code, signed in with my subscription. Before any Claude scoring, check that no ANTHROPIC\_API\_KEY is set in the environment and stop to tell me if one is, because Claude Code would then bill that key instead of my plan.

## Data sources

* Reviews up to September 2023: Amazon Reviews 2023 from McAuley Lab (https://amazon-reviews-2023.github.io, also on Hugging Face as McAuley-Lab/Amazon-Reviews-2023). Download only the categories this company sells in and read the files as a stream, because they are too large to hold in memory. Check the usage terms on the Hugging Face card and in the paper, and tell me what they allow.
* Reviews from July 2023 to today: collect them from Amazon with a signed-in browser (Phase 3). The three-month overlap with the dataset lets us measure how much the scraper misses.
* Financials: revenue from SEC filings on EDGAR; guidance from the company's earnings releases; daily share prices from a free source you name.
* Tone scoring: Jev, TypeSafe's decision model, called through Vercel AI Gateway (Phases 4 and 5).

## Phases

0. **Setup.** Confirm the company's fiscal quarter dates and its official Amazon storefront, each with a source link. List the accounts and API keys I need to create. Walk me through creating a Vercel account and an AI Gateway API key. Check whether Vercel's free monthly credit covers Jev; if it doesn't, have me buy US$5 of AI Gateway credits. Have me switch auto top-up off, set a US$5 budget on the key, and store the key as AI\_GATEWAY\_API\_KEY in a git-ignored .env file. Confirm it works with one test request. Show the folder layout you plan to use.
1. **Catalogue.** Write products.csv with parent ASIN, variant ASINs, title, category, URL, first and last review date, and where each product was found. Use the dataset's store and brand fields plus the live storefront. Keep one row per parent ASIN. List the gaps: products found in only one source, and lookalike products you excluded.
2. **Historical reviews.** Write reviews.csv from the dataset with a review key, parent ASIN, ASIN, date, star rating, title, text, verified-purchase flag, source and source URL. The dataset has no review ID, so build the key from user ID, ASIN and timestamp. Report review counts by fiscal quarter.
3. **Recent reviews.** Use a browser automation library such as Playwright or Selenium with a saved browser profile. Open the window and wait while I sign in by hand; my password stays out of code, files and logs, and the profile folder is git-ignored. Test on three products first. Load one page at a time with a random 3 to 8 second pause, sort by most recent, and stop paging at reviews dated before July 2023. If Amazon shows a CAPTCHA, a sign-in challenge or a block page, save progress, stop the run and tell me. Log every limit you hit, such as the maximum pages per product. Append to reviews.csv in the same columns. Report reviews per product per quarter and the share of dataset reviews from July to September 2023 that the scraper also found.
4. **Jev walkthrough and test run.** Build the Jev spend controls (below) before sending the first request. Explain in plain language what one Jev request contains and what comes back. Using a draft rubric with the four starting tags, send one review and show me the raw request and response with each field explained. Then run 10 reviews chosen to cover short, medium and long text and all five star ratings. Show a table with a text excerpt, tone, reason tag, seller-or-shipping flag, confidence, tokens and cost for each review, plus the total. Ask me for the amount Vercel's AI Gateway usage page shows for this test and compare it with your figure. Then project the cost of 1,000 reviews, 10,000 reviews and the full review file, each as a low-to-high range, using the measured tokens per review and the actual text lengths in reviews.csv.
5. **Scoring.** Score each review with Jev, called through Vercel AI Gateway as typesafe-ai/jev, after reading Vercel's current AI Gateway documentation for Jev. Send one request per review with the review title and text as the state and three questions: tone as a Score question with eleven ordered levels from -5 to +5, the reason tag as a Choice question, and seller-or-shipping-only as a yes/no question (TypeSafe calls this type Noul).

   * Start the tag list with defect, quality decline, price and other; read 200 reviews and propose up to four more tags for my approval.
   * Keep seller-or-shipping reviews out of tone averages and count them separately.
   * Request a specific Jev version if the gateway accepts one. If it accepts only the unversioned name, keep a fixed set of 50 reviews that is re-scored on every weekly run, and tell me when their mean tone moves by more than 0.3, because that means the model changed underneath us.
   * Save the rubric as rubric.md, and store the model name, scoring date and confidence beside every score.
   * At the 200-review stage, score the same 200 reviews with Claude as well, then show me the agreement rate and 20 disagreements. After the full run, list the lowest-confidence reviews for a Claude check.
   * Do all Claude scoring on my plan: in this session for the 200-review sample, and through headless Claude Code (`claude -p`) called from the script if Claude is ever needed for a larger run. Before a Claude run of more than 1,000 reviews, tell me the review count and your estimate of how much of my plan's usage it will take, and wait for my go-ahead.
6. **Signal.** For each fiscal quarter compute mean tone, review count and the share of each reason tag. The signal is the quarter's mean tone minus the average of the previous four quarters' means. Flag any quarter with fewer than 100 scored reviews as sparse. Plot the signal and the counts over time and mark the point where the data source changes from dataset to scraper.
7. **Test.** Use as many complete fiscal quarters as the data supports. Hold out the most recent eight and leave their financial results unloaded. Using earlier quarters only, propose a prediction rule that links the signal to year-over-year growth in total revenue for the same quarter, write it in rules.md, and wait for my approval. Commit rules.md, then load the held-out quarters and report each one's prediction, actual result, and hit or miss. Revenue is the only scored target. Show guidance changes (raised, held, lowered) and the share-price move from the close before each earnings release to the close after, less the market index, as charts beside the signal, unscored. State the sample size and say plainly what eight quarters can and cannot show.
8. **Weekly update.** Write one command that collects only reviews newer than the latest stored date for each product, appends them, scores only the new rows, re-scores the 50-review check set, checks the storefront for new products and redraws the charts. Mark products and quarters with too little history instead of scoring them. The weekly command obeys the same spend controls. If the week's new reviews exceed a cap, score up to the cap, leave the rest for the next run and say so in the output.

## Jev spend controls

Build these before the first Jev request is sent. They apply to every phase that calls Jev.

* Put max\_calls\_per\_run (default 1,000), max\_usd\_per\_run (default 1.00) and max\_usd\_project (default 10.00) in the config file. Check all three before every request and stop cleanly, with progress saved, when the next request would pass any of them. Only I change these numbers.
* Keep a ledger file that records the time, review key, tokens reported in Jev's response and cost of every request. Work out cost from those reported tokens and a price stored in the config, with the date you confirmed it on Vercel's model page for Jev.
* Provide a dry-run mode that prints the number of reviews, estimated tokens and estimated cost without sending anything, and run it before every scoring run.
* Scale up in stages: 10, 200, 1,000, then the rest. After each stage show projected against actual cost, ask me for the figure on Vercel's AI Gateway usage page, and adjust the estimate by the ratio between the two. Stop and tell me if they differ by more than 20%. Wait for my go-ahead before the next stage.
* Skip any review already scored with the same rubric and model version. Retry a failed request at most twice, count retries against the caps, and stop the run after five failures in a row.
* Send at most the first 4,000 characters of a review and mark the reviews that were cut.
* Before the first paid request, have me confirm that auto top-up is off and the key budget is set. Treat a 403 or "no providers available" response as a reason to stop and tell me, with no retries.

## Output format

A git repository with the CSV files, rubric.md, rules.md, the ledger, the charts as PNG files, report.md with the results, and a README giving setup steps plus measured run times and costs. At each stop, give me the key numbers, one chart or a 10-row sample, and what you need from me, in under 300 words.

## What done looks like

* products.csv has no repeated parent ASIN and lists its gaps.
* rules.md was committed before the held-out results were loaded, and the results table shows all eight held-out quarters, misses included.
* Running the weekly command twice in a row adds no rows the second time.
* With max\_calls\_per\_run set to 5, running the scorer on 20 reviews sends exactly five requests.

## If information is missing

When a source can't be reached, a field is absent or a choice is mine to make, say what is missing and what you would assume, record it in ASSUMPTIONS.md, and wait at the next stop.

## What a beginner would miss

End report.md with a section answering "What would most people miss here that an expert would not?", limited to three points, each with why it matters.

