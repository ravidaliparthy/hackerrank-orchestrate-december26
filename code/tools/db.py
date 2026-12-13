"""Database, CSV, and brief loading helpers with strict as_of cutoff enforcement."""

from __future__ import annotations

import csv
import glob
import os
import re
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = REPO_ROOT / "dataset"


def get_connection(db_name: str) -> sqlite3.Connection:
    """Open a read-only SQLite connection to a dataset database."""
    db_path = DATASET_DIR / db_name
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")
    uri = f"file:{db_path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def is_on_or_before(date_str: Optional[str], as_of: str) -> bool:
    """Return True if date_str is non-empty and ISO-date <= as_of."""
    if not date_str:
        return False
    return str(date_str).strip()[:10] <= str(as_of).strip()[:10]


def is_settled_by(reported_on: Optional[str], settles_on: Optional[str], as_of: str) -> bool:
    """Return True if a report is published by as_of and not still open past as_of."""
    if not is_on_or_before(reported_on, as_of):
        return False
    if settles_on and not is_on_or_before(settles_on, as_of):
        return False
    return True


@lru_cache(maxsize=2)
def load_requests(use_sample: bool = False) -> Dict[str, Dict[str, Any]]:
    """Load marketing requests keyed by case_id."""
    filename = "sample_marketing_requests.csv" if use_sample else "marketing_requests.csv"
    path = DATASET_DIR / filename
    out: Dict[str, Dict[str, Any]] = {}
    with open(path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["case_id"]] = dict(row)
    return out


@lru_cache(maxsize=1)
def load_brief_index() -> Dict[str, Path]:
    """Map campaign_id (e.g. campaign_03) to its markdown brief file."""
    index: Dict[str, Path] = {}
    for path in sorted((DATASET_DIR / "campaign_briefs").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r"\bcampaign_\d+\b", text)
        if m:
            index[m.group(0)] = path
    return index


def read_brief(campaign_id: str) -> Dict[str, Any]:
    """Return campaign brief content and file path for campaign_id."""
    index = load_brief_index()
    path = index.get(campaign_id)
    if not path:
        return {"error": f"No brief found for {campaign_id}"}
    return {
        "source_id": campaign_id,
        "file": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "content": path.read_text(encoding="utf-8"),
    }
