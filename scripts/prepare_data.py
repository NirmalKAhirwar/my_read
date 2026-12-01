#!/usr/bin/env python3
"""Verify the project datasets and restore ``Books.csv`` if needed.

``datasets/Books.csv`` is stored with Git LFS. A fresh checkout made without
Git LFS contains a 130-byte pointer file instead of the real 70 MB CSV, which
makes the notebook and the model pipeline fail with confusing errors. This
script:

1. reports the size of all three datasets;
2. leaves everything alone when ``Books.csv`` already contains real data;
3. otherwise runs ``git lfs pull`` for the file;
4. runs a cheap sanity check so failures surface here, not during a model build.

The script is idempotent and safe to run at any time.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "datasets"
BOOKS_CSV = DATASETS / "Books.csv"
RATINGS_CSV = DATASETS / "Ratings.csv"
USERS_CSV = DATASETS / "Users.csv"

MIN_REAL_CSV_BYTES = 1_000_000


def is_lfs_pointer(path: Path) -> bool:
    """Return True when *path* is a Git LFS pointer rather than real data."""
    if not path.exists() or path.stat().st_size > 1024:
        return False
    try:
        head = path.read_text(encoding="utf-8", errors="ignore")[:200]
    except OSError:
        return False
    return head.startswith("version https://git-lfs.github.com/spec/v1")


def describe(path: Path) -> str:
    if not path.exists():
        return f"{path.relative_to(ROOT)}: missing"
    if is_lfs_pointer(path):
        return f"{path.relative_to(ROOT)}: Git LFS pointer (needs restore)"
    size_mb = path.stat().st_size / 1_048_576
    return f"{path.relative_to(ROOT)}: {size_mb:.1f} MB"


def restore_books_csv() -> bool:
    if BOOKS_CSV.exists() and not is_lfs_pointer(BOOKS_CSV):
        if BOOKS_CSV.stat().st_size >= MIN_REAL_CSV_BYTES:
            print(f"[ok] {describe(BOOKS_CSV)}")
            return True
        print(f"[warn] {describe(BOOKS_CSV)} (suspiciously small)")

    print("[..] restoring datasets/Books.csv with 'git lfs pull' ...")
    try:
        subprocess.run(
            ["git", "lfs", "pull", "--include=datasets/Books.csv"],
            cwd=ROOT,
            check=True,
            timeout=600,
        )
    except Exception as exc:  # noqa: BLE001  # pragma: no cover - network dependent
        print(f"[error] git lfs pull failed: {exc}")
        return False

    if BOOKS_CSV.exists() and not is_lfs_pointer(BOOKS_CSV):
        print(f"[ok] {describe(BOOKS_CSV)}")
        return True

    print(
        "[error] could not restore datasets/Books.csv.\n"
        "        Install Git LFS and run 'git lfs pull', or place a real\n"
        "        datasets/Books.csv next to this project."
    )
    return False


def count_rows(path: Path) -> int:
    """Count CSV data rows without parsing the whole file with pandas."""
    with path.open("rb") as fh:
        return max(sum(1 for _ in fh) - 1, 0)


def main() -> int:
    print("Dataset status")
    for path in (BOOKS_CSV, RATINGS_CSV, USERS_CSV):
        print(f"  - {describe(path)}")

    for path in (RATINGS_CSV, USERS_CSV):
        if is_lfs_pointer(path):
            print(f"[error] {path.name} is an unresolved Git LFS pointer. Run 'git lfs pull'.")
            return 1

    if not restore_books_csv():
        return 1

    # Cheap sanity check so failures surface here, not inside the model build.
    # Reading only User-ID keeps this to a couple of seconds on the 22 MB file.
    ratings = pd.read_csv(RATINGS_CSV, usecols=["User-ID"])
    print(
        f"[ok] {count_rows(BOOKS_CSV):,} books, {len(ratings):,} ratings, "
        f"{ratings['User-ID'].nunique():,} raters"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
