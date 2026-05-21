"""
fetcher.py — fetch before/after page content for each CSV row
and store cleaned text in SQLite.

Usage:
    python fetcher.py              # runs all rows
    python fetcher.py --limit 10   # test on first 10 rows
    python fetcher.py --substance-only  # only rows where substance_change = 1
"""

import argparse
import json
import logging
import sqlite3
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from bs4 import BeautifulSoup
from wayback import WaybackClient, WaybackSession
from wayback.exceptions import (
    MementoPlaybackError,
    NoMementoError,
    BlockedByRobotsError,
    BlockedSiteError,
    WaybackRetryError,
)

from db import DB_PATH, get_conn, init_db

# ── logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler("logs/fetcher.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# ── constants ─────────────────────────────────────────────────────────────────

CSV_PATH = "data/tracker.csv"
SLEEP_BETWEEN_ROWS = 3   # seconds — be polite
EDGI_API_PREFIX = "https://api.monitoring.envirodatagov.org"

# ── HTML parsing ──────────────────────────────────────────────────────────────

def extract_text_and_links(html: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "html.parser")

    # Strip Wayback Machine injected toolbar and metadata
    for tag in soup.find_all(id=["wm-ipp-base", "wm-ipp", "donato"]):
        tag.decompose()
    for tag in soup.find_all("div", class_=lambda c: c and "wb-" in c):
        tag.decompose()

    # Extract links before stripping tags
    links = [
        a.get("href", "").strip()
        for a in soup.find_all("a", href=True)
        if a.get("href", "").strip()
    ]

    # Get body text
    body = soup.find("body") or soup
    text = body.get_text(separator=" ", strip=True)

    # Collapse whitespace
    text = " ".join(text.split())

    return text, links


# ── URL type detection ────────────────────────────────────────────────────────

def is_wayback_url(url: str) -> bool:
    return url.startswith("https://web.archive.org/web/")

def is_edgi_api_url(url: str) -> bool:
    return url.startswith(EDGI_API_PREFIX)


# ── fetching ──────────────────────────────────────────────────────────────────

def fetch_wayback(client: WaybackClient, url: str) -> tuple[str | None, str]:
    """
    Fetch a Wayback Machine URL. Returns (html, status).
    status is one of: 'success', 'no_memento', 'playback_error',
                      'blocked', 'retry_error', 'error'
    """
    try:
        memento = client.get_memento(url)
        html = memento.text
        memento.close()
        return html, "success"
    except NoMementoError:
        return None, "no_memento"
    except MementoPlaybackError:
        return None, "playback_error"
    except (BlockedByRobotsError, BlockedSiteError):
        return None, "blocked"
    except WaybackRetryError:
        return None, "retry_error"
    except Exception as e:
        return None, f"error: {type(e).__name__}: {e}"


def fetch_edgi_api(url: str) -> tuple[str | None, str]:
    """
    Fetch an EDGI monitoring API URL directly.
    Returns (html, status).
    """
    try:
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200:
            return resp.text, "success"
        elif resp.status_code == 403:
            return None, "403"
        elif resp.status_code == 404:
            return None, "404"
        else:
            return None, f"http_{resp.status_code}"
    except requests.RequestException as e:
        return None, f"error: {e}"


def fetch_url(client: WaybackClient, url: str) -> tuple[str | None, str]:
    """Route to the right fetch method based on URL type."""
    if not url or pd.isna(url):
        return None, "no_url"
    url = url.strip()
    if is_wayback_url(url):
        return fetch_wayback(client, url)
    elif is_edgi_api_url(url):
        return fetch_edgi_api(url)
    else:
        return None, f"unknown_url_type: {url[:60]}"


# ── CSV loading ───────────────────────────────────────────────────────────────

def load_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, header=None, skiprows=2)
    df.columns = [
        "csv_row", "date_found", "agency", "page_name", "url",
        "side_by_side", "before_url", "after_url", "iawm_url",
        "access_change", "substance_change", "brief_description",
        "topic_1", "topic_2"
    ]
    # Drop completely empty rows
    df = df.dropna(subset=["csv_row"])
    df["csv_row"] = df["csv_row"].astype(int)
    return df


# ── already-fetched check ─────────────────────────────────────────────────────

def already_fetched(conn: sqlite3.Connection, csv_row: int) -> bool:
    cur = conn.execute(
        "SELECT 1 FROM pages WHERE csv_row = ?", (csv_row,)
    )
    return cur.fetchone() is not None


# ── write row ─────────────────────────────────────────────────────────────────

def write_row(conn: sqlite3.Connection, row: dict):
    conn.execute("""
        INSERT OR IGNORE INTO pages (
            csv_row, agency, page_name, url, date_found,
            access_change, substance_change, brief_description,
            topic_1, topic_2,
            before_wayback_url, after_wayback_url,
            before_text, after_text,
            before_links, after_links,
            before_word_count, after_word_count,
            fetch_status, fetch_notes, fetched_at
        ) VALUES (
            :csv_row, :agency, :page_name, :url, :date_found,
            :access_change, :substance_change, :brief_description,
            :topic_1, :topic_2,
            :before_wayback_url, :after_wayback_url,
            :before_text, :after_text,
            :before_links, :after_links,
            :before_word_count, :after_word_count,
            :fetch_status, :fetch_notes, :fetched_at
        )
    """, row)
    conn.commit()


# ── main ──────────────────────────────────────────────────────────────────────

def run(limit: int | None = None, substance_only: bool = False):
    init_db()
    df = load_csv(CSV_PATH)

    if substance_only:
        df = df[df["substance_change"] == 1]
        log.info(f"Filtered to substance_change=1: {len(df)} rows")

    if limit:
        df = df.head(limit)
        log.info(f"Limited to first {limit} rows")

    log.info(f"Total rows to process: {len(df)}")

    session = WaybackSession(
        retries=3,
        backoff=2,
        memento_calls_per_second=2,   # conservative — be polite
    )
    client = WaybackClient(session=session)
    conn = get_conn()

    success = skip = fail = 0

    for _, csv_row in df.iterrows():
        row_num = int(csv_row["csv_row"])

        if already_fetched(conn, row_num):
            log.info(f"Row {row_num}: already fetched, skipping")
            skip += 1
            continue

        log.info(f"Row {row_num}: {csv_row['agency']} — {csv_row['page_name'][:60]}")

        # Fetch before
        before_html, before_status = fetch_url(client, csv_row["before_url"])
        if before_html:
            before_text, before_links = extract_text_and_links(before_html)
        else:
            before_text, before_links = None, []

        # Fetch after
        after_html, after_status = fetch_url(client, csv_row["after_url"])
        if after_html:
            after_text, after_links = extract_text_and_links(after_html)
        else:
            after_text, after_links = None, []

        # Determine overall fetch status
        if before_status == "success" and after_status == "success":
            fetch_status = "success"
        elif before_status == "success" or after_status == "success":
            fetch_status = "partial"
        else:
            fetch_status = "failed"

        fetch_notes = json.dumps({
            "before": before_status,
            "after": after_status
        })

        if fetch_status == "success":
            success += 1
        else:
            fail += 1

        write_row(conn, {
            "csv_row": row_num,
            "agency": csv_row["agency"],
            "page_name": csv_row["page_name"],
            "url": csv_row["url"],
            "date_found": csv_row["date_found"],
            "access_change": csv_row["access_change"],
            "substance_change": csv_row["substance_change"],
            "brief_description": csv_row["brief_description"],
            "topic_1": csv_row["topic_1"],
            "topic_2": csv_row["topic_2"],
            "before_wayback_url": csv_row["before_url"],
            "after_wayback_url": csv_row["after_url"],
            "before_text": before_text,
            "after_text": after_text,
            "before_links": json.dumps(before_links),
            "after_links": json.dumps(after_links),
            "before_word_count": len(before_text.split()) if before_text else None,
            "after_word_count": len(after_text.split()) if after_text else None,
            "fetch_status": fetch_status,
            "fetch_notes": fetch_notes,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        })

        log.info(f"  before={before_status} after={after_status} → {fetch_status}")
        time.sleep(SLEEP_BETWEEN_ROWS)

    conn.close()
    log.info(f"\nDone. success={success} skipped={skip} failed={fail}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--substance-only", action="store_true")
    args = parser.parse_args()
    run(limit=args.limit, substance_only=args.substance_only)
