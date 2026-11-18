# Phase 1: product catalogue

Written by `uv run python -m tone_signal.catalogue`. Re-run it to refresh this file.

## How to read the files

- A **parent ASIN** is Amazon's ID for a product; a **variant ASIN** is the ID of one colour or size of it. Variants listed are only those seen in the dataset's reviews, so a blank cell means none was seen.
- **found_in** says which source listed the product. **brand** is the brand named in the title and can differ from **store**, which is wrong on some old listings.
- **dataset_reviews** and the first and last review dates cover the whole dataset back to 1999, before the study window is applied.
- The **url** is built from the parent ASIN and has not been opened.
- A **near-miss** is a listing that mentions the company but was left out, for example a third-party case.

## Counts

- Products in `data/products.csv`: **3,659** (one row per parent ASIN, no repeats)
- Found in the dataset: 3,659, of which 3,659 have at least one dataset review
- Dataset reviews attached to these products: 675,059
- Candidates examined: 12,037; near-misses left out: 5,324 (listed in `data/products_excluded.csv`)

| Brand | Products | Dataset reviews |
|---|---|---|
| Logitech | 2,629 | 469,216 |
| Logitech G | 303 | 107,124 |
| Ultimate Ears | 220 | 27,883 |
| Blue Microphones | 211 | 26,640 |
| ASTRO Gaming | 97 | 17,781 |
| Saitek | 94 | 3,612 |
| Jaybird | 84 | 21,775 |
| Mevo | 14 | 615 |
| Loupedeck | 5 | 399 |
| Logitech for Creators | 2 | 14 |

| Dataset file | Products |
|---|---|
| Electronics | 2,957 |
| Video_Games | 441 |
| Musical_Instruments | 180 |
| Office_Products | 45 |
| Cell_Phones_and_Accessories | 36 |

## Gaps

### Products found in only one source

- **The live storefront could not be collected.** Amazon refused the browser the collector uses (ASSUMPTIONS.md A3), so every product is "dataset only".
- Missing as a result: products launched after about September 2023, and products the dataset never saw a review for.

### Lookalike and near-miss products left out

| Reason | Products |
|---|---|
| third-party accessory made for the company's products | 3,649 |
| renewed, refurbished or used unit resold by others | 985 |
| title mentions the company but the listing belongs to another store | 561 |
| company store name, but the title names another maker or no brand can be confirmed | 45 |
| third-party accessory filed under a company store name | 37 |
| brand field names the company but the listing belongs to another store | 31 |
| Mad Catz product line that Logitech did not acquire | 15 |
| unrelated product sold under a 'Blue' store name | 1 |

### Limits of the dataset that cannot be fixed here

- About a quarter of reviewed products in the dataset have no description record. A Logitech product in that group cannot be recognised, because the review rows carry no title or brand.
- Products are matched by the listing's store name. A genuine product listed under an unusual store name is missed unless the name is in `STORE_TO_BRAND` in `catalogue.py`.
