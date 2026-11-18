"""Phase 1, step 3: list the products shown on the company's live Amazon storefronts.

Run with:  uv run python -m tone_signal.storefront

You run this yourself, because Amazon refuses pages to AI assistants. It opens
a normal browser window (Chrome if installed, otherwise Edge) using a profile
folder kept in browser_profile/ (git-ignored), visits each storefront address
in config.toml and the store's own sub-pages, and writes every product it sees
to data/interim/storefront_products.csv.

Rules it follows:
- one page at a time, with a random 3 to 8 second pause between pages;
- no sign-in is needed, and no password is ever typed, read or stored by it;
- if Amazon shows a CAPTCHA, a sign-in page or a block page, it saves what it
  has, stops, and tells you. It never tries to get past one;
- it stops at max_pages_per_store sub-pages per store and logs when it does.

Re-running it continues from where it stopped: pages already saved are skipped.
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from tone_signal.settings import ROOT, load_config

PROFILE_DIR = ROOT / "browser_profile"
OUTPUT_PATH = ROOT / "data" / "interim" / "storefront_products.csv"
PAGES_DONE_PATH = ROOT / "data" / "interim" / "storefront_pages_done.csv"
LOG_PATH = ROOT / "logs" / "storefront.log"
FIELDS = ["asin", "title", "store_url", "page_url", "seen_on"]
MAX_PAGES_PER_STORE = 60
PAUSE_SECONDS = (3.0, 8.0)

ASIN_IN_LINK = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?]|$)")
STORE_PAGE_ID = re.compile(r"/page/([0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12})", re.IGNORECASE)
BLOCK_SIGNS = (
    "enter the characters you see below",
    "type the characters you see in this image",
    "sorry, we just need to make sure you're not a robot",
    "access restricted",
    "to discuss automated access to amazon data",
    "robot check",
    "solve this puzzle",
)

# Runs inside the page: every product link with the best available title text.
COLLECT_LINKS_JS = """
() => Array.from(document.querySelectorAll('a[href]')).map(a => ({
    href: a.getAttribute('href'),
    text: (a.getAttribute('aria-label') || a.getAttribute('title') || a.innerText ||
           (a.querySelector('img') ? a.querySelector('img').getAttribute('alt') : '') || '').trim()
}))
"""


class Blocked(Exception):
    """Amazon showed a CAPTCHA, sign-in or block page."""


def log(message: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}"
    print(line, flush=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def store_page_id(url: str) -> str | None:
    """The page ID in a storefront address, upper-cased, or None."""
    match = STORE_PAGE_ID.search(url)
    return match.group(1).upper() if match else None


def clean_store_url(url: str) -> str:
    """Drop tracking parameters so the same page is recognised however it was reached."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def block_reason(url: str, title: str, body_text: str, status: int | None) -> str | None:
    """Say why a page counts as a block, or None when it looks like a normal page."""
    lowered = (title + "\n" + body_text[:5000]).lower()
    if "/ap/signin" in url or "/ap/cvf" in url:
        return "Amazon asked for a sign-in"
    if "/errors/validatecaptcha" in url.lower():
        return "Amazon showed a CAPTCHA"
    for sign in BLOCK_SIGNS:
        if sign in lowered:
            return f"Amazon showed a block or CAPTCHA page ('{sign}')"
    if status is not None and status >= 400:
        return f"Amazon answered with error {status}"
    return None


def extract_products(links: list[dict]) -> dict[str, str]:
    """Map ASIN -> longest title seen, from the links found on one page."""
    products: dict[str, str] = {}
    for link in links:
        match = ASIN_IN_LINK.search(link.get("href") or "")
        if not match:
            continue
        asin = match.group(1)
        text = " ".join((link.get("text") or "").split())
        if len(text) > len(products.get(asin, "")):
            products[asin] = text
        products.setdefault(asin, "")
    return products


def extract_store_pages(links: list[dict], base_url: str) -> list[str]:
    """Addresses of other storefront pages linked from this one, without duplicates."""
    found: dict[str, str] = {}
    for link in links:
        href = link.get("href") or ""
        if "/stores/" not in href:
            continue
        page_id = store_page_id(href)
        if page_id and page_id not in found:
            found[page_id] = clean_store_url(urljoin(base_url, href))
    return list(found.values())


def read_done_pages() -> set[str]:
    if not PAGES_DONE_PATH.exists():
        return set()
    with PAGES_DONE_PATH.open(encoding="utf-8", newline="") as handle:
        return {row[0] for row in csv.reader(handle) if row}


def append_rows(rows: list[dict]) -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    is_new = not OUTPUT_PATH.exists()
    with OUTPUT_PATH.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerows(rows)


def mark_done(page_id: str) -> None:
    with PAGES_DONE_PATH.open("a", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerow([page_id])


def visit(page, url: str) -> list[dict]:
    """Open one page, scroll so lazy sections load, and return its links."""
    response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    page.wait_for_timeout(2500)
    reason = block_reason(page.url, page.title(), page.inner_text("body"), response.status if response else None)
    if reason:
        raise Blocked(reason)
    previous_height = 0
    for _ in range(40):  # scroll in steps until the page stops growing
        page.mouse.wheel(0, 2500)
        page.wait_for_timeout(700)
        height = page.evaluate("document.documentElement.scrollHeight")
        at_bottom = page.evaluate("window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 50")
        if at_bottom and height == previous_height:
            break
        previous_height = height
    reason = block_reason(page.url, page.title(), page.inner_text("body"), None)
    if reason:
        raise Blocked(reason)
    return page.evaluate(COLLECT_LINKS_JS)


def crawl_store(page, store_url: str, done: set[str], max_pages: int) -> int:
    """Visit a store's root page and its sub-pages. Returns the number of new products rows."""
    queue = [clean_store_url(store_url)]
    queued_ids = {store_page_id(store_url)}
    visited = 0
    new_rows = 0
    while queue:
        if visited >= max_pages:
            log(f"LIMIT: stopped at {max_pages} pages for {store_url}; {len(queue)} sub-pages not visited")
            break
        url = queue.pop(0)
        page_id = store_page_id(url) or url
        if page_id in done:
            continue
        links = visit(page, url)
        visited += 1
        products = extract_products(links)
        append_rows(
            [
                {"asin": asin, "title": title, "store_url": store_url, "page_url": url, "seen_on": date.today().isoformat()}
                for asin, title in products.items()
            ]
        )
        mark_done(page_id)
        done.add(page_id)
        new_rows += len(products)
        for sub_url in extract_store_pages(links, url):
            sub_id = store_page_id(sub_url)
            if sub_id not in queued_ids and sub_id not in done:
                queued_ids.add(sub_id)
                queue.append(sub_url)
        log(f"page {visited}: {len(products)} products, {len(queue)} sub-pages waiting  {url}")
        time.sleep(random.uniform(*PAUSE_SECONDS))
    return new_rows


def signin_test(page, store_url: str) -> int:
    """One-page test: does Amazon serve a store page to this window once you are signed in?

    The window opens on a blank page. You type Amazon's address and sign in
    yourself; this script never sees, types or stores your password. After you
    press Enter in the terminal it opens exactly one store page and reports the
    result. It saves nothing to the catalogue files.
    """
    print()
    print("A browser window is open. In that window:")
    print("  1. Type  amazon.com  in the address bar and press Enter.")
    print("  2. Sign in to your Amazon account by hand, as you normally would.")
    print("  3. If Amazon shows an error or a puzzle instead, do nothing more in the window.")
    print()
    input("When you are signed in (or stuck), come back here and press Enter... ")
    try:
        links = visit(page, clean_store_url(store_url))
    except Blocked as stop:
        log(f"SIGN-IN TEST FAILED: {stop}. Page title: '{page.title()[:80]}'. Address: {page.url[:120]}")
        return 3
    products = extract_products(links)
    sub_pages = extract_store_pages(links, store_url)
    log(f"SIGN-IN TEST PASSED: store page loaded with {len(products)} products and {len(sub_pages)} sub-page links.")
    for asin, title in list(products.items())[:5]:
        print(f"    {asin}  {title[:70]}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List products on the live Amazon storefronts in config.toml.")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES_PER_STORE, help="sub-pages to visit per store")
    parser.add_argument("--first-store-only", action="store_true", help="test run: only the main store")
    parser.add_argument(
        "--signin-test", action="store_true",
        help="wait while you sign in by hand, then try ONE store page and report what Amazon answers",
    )
    args = parser.parse_args(argv)

    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("STOP: the browser library is missing. Run: uv sync")
        return 2

    catalogue = load_config()["catalogue"]
    stores = [catalogue["storefront_url"], *catalogue.get("confirmed_storefront_urls", []), *catalogue.get("other_storefront_urls", [])]
    stores = list(dict.fromkeys(clean_store_url(url) for url in stores))
    if args.first_store_only:
        stores = stores[:1]
    done = read_done_pages()
    PROFILE_DIR.mkdir(exist_ok=True)

    with sync_playwright() as playwright:
        context = None
        for channel in ("chrome", "msedge"):
            try:
                context = playwright.chromium.launch_persistent_context(
                    str(PROFILE_DIR), channel=channel, headless=False, viewport={"width": 1280, "height": 900}
                )
                log(f"opened {channel} with the saved profile in browser_profile/")
                break
            except PlaywrightError:
                continue
        if context is None:
            print("STOP: could not open Chrome or Edge.")
            return 2
        page = context.pages[0] if context.pages else context.new_page()
        if args.signin_test:
            try:
                return signin_test(page, stores[0])
            finally:
                context.close()
        try:
            for store_url in stores:
                log(f"store: {store_url}")
                rows = crawl_store(page, store_url, done, args.max_pages)
                log(f"store finished: {rows} product rows added")
        except Blocked as stop:
            log(f"STOPPED: {stop}. Progress is saved. Do not retry straight away; tell Claude what the window shows.")
            return 3
        except PlaywrightError as problem:
            log(f"STOPPED: browser problem ({type(problem).__name__}). Progress is saved; run the command again to continue.")
            return 1
        finally:
            context.close()
    log(f"Done. Products are in {OUTPUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
