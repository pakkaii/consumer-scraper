"""Downloads the dataset files named in config.toml into data/raw/ (git-ignored).

Run with:  uv run python -m tone_signal.download            (metadata and reviews)
           uv run python -m tone_signal.download --only meta

Files are saved compressed, exactly as served. A download that was cut off
resumes where it stopped. A finished file is recognised by its size and skipped.
The files are large (about 15 GB in total), so later steps read them line by
line instead of loading them into memory.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import requests

from tone_signal.settings import ROOT, SetupError, load_config

RAW_DIR = ROOT / "data" / "raw"
CHUNK_BYTES = 4 * 1024 * 1024
USER_AGENT = "tone-signal-research/0.1 (python-requests)"


def raw_path(kind: str, category: str) -> Path:
    """Where a category's review or metadata file lives on disk."""
    name = f"{category}.jsonl.gz" if kind == "review" else f"meta_{category}.jsonl.gz"
    return RAW_DIR / name


def download_one(url: str, target: Path) -> str:
    """Fetch url into target, resuming a partial file. Returns a one-line status."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    head = requests.head(url, headers={"User-Agent": USER_AGENT}, timeout=60, allow_redirects=True)
    head.raise_for_status()
    total = int(head.headers.get("Content-Length", 0))
    if target.exists() and total and target.stat().st_size == total:
        return f"already complete ({total / 1e9:.2f} GB)"

    done = partial.stat().st_size if partial.exists() else 0
    if total and done > total:
        partial.unlink()
        done = 0
    headers = {"User-Agent": USER_AGENT}
    if done:
        headers["Range"] = f"bytes={done}-"
    started = time.time()
    with requests.get(url, headers=headers, stream=True, timeout=120) as response:
        if done and response.status_code != 206:  # server ignored the resume request
            done = 0
        response.raise_for_status()
        with partial.open("ab" if done else "wb") as handle:
            last_report = time.time()
            for chunk in response.iter_content(CHUNK_BYTES):
                handle.write(chunk)
                done += len(chunk)
                if time.time() - last_report > 30:
                    share = f"{100 * done / total:.0f}%" if total else "?"
                    print(f"    {target.name}: {done / 1e9:.2f} GB ({share})", flush=True)
                    last_report = time.time()
    if total and done != total:
        raise OSError(f"{target.name}: got {done} of {total} bytes; run the command again to resume")
    partial.replace(target)
    return f"downloaded {done / 1e9:.2f} GB in {time.time() - started:.0f} s"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download the dataset files listed in config.toml.")
    parser.add_argument("--only", choices=["meta", "review"], help="download just one kind of file")
    args = parser.parse_args(argv)
    try:
        dataset = load_config()["dataset"]
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2
    kinds = [args.only] if args.only else ["meta", "review"]
    failed = 0
    for kind in kinds:
        for category in dataset["categories"]:
            url = dataset[f"{kind}_url"].format(category=category)
            target = raw_path(kind, category)
            for attempt in (1, 2, 3):
                try:
                    print(f"  {target.name}: {download_one(url, target)}", flush=True)
                    break
                except (requests.RequestException, OSError) as problem:
                    print(f"  {target.name}: attempt {attempt} failed ({type(problem).__name__}: {problem})", flush=True)
                    time.sleep(10)
            else:
                failed += 1
    print("All files present." if not failed else f"{failed} file(s) incomplete; run the command again to resume.")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
