"""
terminology_shift.py — detect terms that systematically disappeared or
appeared across the corpus of before/after page pairs.

Usage:
    python terminology_shift.py
    python terminology_shift.py --top 50
    python terminology_shift.py --agency EPA
"""

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict

# ── stopwords ─────────────────────────────────────────────────────────────────

STOPWORDS = {
    "subdomain", "broad", "wide", "often", "captures", "running", "frequently-updated",
    "wayback", "machine", "archive", "machine archive", "internet archive", "wayback machine", "capture", "captured", "collected",
    "collection", "collections", "crawls", "crawl", "timestamps", "timestamp",
    "outlinks", "success", "fail", "domain", "internet", "focused", "single",
    "narrow", "opposed", "frequently", "webcrawl", "organization", "save",
    "padlock", "locked", "mar", "apr", "aug", "sep", "oct", "nov", "dec",
    "jan", "feb", "jul", "jun", "edgi", "monitor", "now", "find", "please",
    "back", "home", "see", "many", "system", "time", "available", "resources",
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "shall", "can", "this", "that",
    "these", "those", "it", "its", "as", "if", "not", "no", "so", "up",
    "out", "about", "into", "than", "then", "when", "where", "which",
    "who", "how", "all", "each", "more", "also", "other", "new", "use",
    "used", "using", "page", "site", "web", "gov", "www", "http", "https",
    "com", "org", "net", "you", "your", "we", "our", "us", "they", "them",
    "their", "he", "she", "his", "her", "what", "there", "any", "some",
    "such", "between", "through", "during", "including", "following",
    "over", "under", "between", "after", "before", "without",
}

# ── tokenization ──────────────────────────────────────────────────────────────

def tokenize(text: str) -> list[str]:
    """Lowercase, strip punctuation, remove stopwords and short tokens."""
    if not text:
        return []
    text = text.lower()
    tokens = re.findall(r'\b[a-z][a-z\-]{2,}\b', text)
    return [t for t in tokens if t not in STOPWORDS]


def bigrams(tokens: list[str]) -> list[str]:
    """Generate bigrams from token list."""
    return [f"{tokens[i]} {tokens[i+1]}" for i in range(len(tokens) - 1)]


# ── term frequency per document ───────────────────────────────────────────────

def term_freq(text: str, use_bigrams: bool = True) -> Counter:
    tokens = tokenize(text)
    counts = Counter(tokens)
    if use_bigrams:
        counts.update(Counter(bigrams(tokens)))
    return counts


# ── main analysis ─────────────────────────────────────────────────────────────

def run(top_n: int = 30, agency: str | None = None):
    conn = sqlite3.connect("data/epa_tracker.db")

    query = """
        SELECT csv_row, agency, page_name, topic_1,
               before_text, after_text
        FROM pages
        WHERE fetch_status = 'success'
        AND before_word_count > 200
        AND after_word_count > 200
        AND substance_change = 1
    """
    params = []
    if agency:
        query += " AND agency = ?"
        params.append(agency)

    rows = conn.execute(query, params).fetchall()
    conn.close()

    print(f"Analyzing {len(rows)} rows...\n")

    # For each term, track how many docs it disappeared from / appeared in
    disappeared = Counter()   # term → count of docs where it was removed
    appeared    = Counter()   # term → count of docs where it was added

    # Also track by agency and topic
    disappeared_by_agency = defaultdict(Counter)
    appeared_by_agency    = defaultdict(Counter)
    disappeared_by_topic  = defaultdict(Counter)

    for csv_row, ag, page_name, topic, before_text, after_text in rows:
        before_terms = term_freq(before_text)
        after_terms  = term_freq(after_text)

        before_set = set(before_terms.keys())
        after_set  = set(after_terms.keys())

        removed  = before_set - after_set
        added    = after_set  - before_set

        for term in removed:
            disappeared[term] += 1
            disappeared_by_agency[ag][term] += 1
            if topic:
                disappeared_by_topic[topic][term] += 1

        for term in added:
            appeared[term] += 1
            appeared_by_agency[ag][term] += 1

    # ── print results ─────────────────────────────────────────────────────────

    print(f"{'='*60}")
    print(f"TOP {top_n} TERMS REMOVED FROM FEDERAL ENVIRONMENTAL PAGES")
    print(f"{'='*60}")
    print(f"{'Term':<35} {'Pages removed from'}")
    print(f"{'-'*50}")
    for term, count in disappeared.most_common(top_n):
        print(f"{term:<35} {count}")

    print()
    print(f"{'='*60}")
    print(f"TOP {top_n} TERMS ADDED TO FEDERAL ENVIRONMENTAL PAGES")
    print(f"{'='*60}")
    print(f"{'Term':<35} {'Pages added to'}")
    print(f"{'-'*50}")
    for term, count in appeared.most_common(top_n):
        print(f"{term:<35} {count}")

    print()
    print(f"{'='*60}")
    print("TOP REMOVED TERMS BY AGENCY (top 10 each)")
    print(f"{'='*60}")
    for ag in sorted(disappeared_by_agency.keys(), key=lambda x: x or ""):
        top = disappeared_by_agency[ag].most_common(10)
        print(f"\n{ag}:")
        for term, count in top:
            print(f"  {term:<35} {count}")

    print()
    print(f"{'='*60}")
    print("TOP REMOVED TERMS BY TOPIC")
    print(f"{'='*60}")
    for topic in sorted(disappeared_by_topic.keys(), key=lambda x: x or ""):
        top = disappeared_by_topic[topic].most_common(10)
        print(f"\n{topic}:")
        for term, count in top:
            print(f"  {term:<35} {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=30)
    parser.add_argument("--agency", type=str, default=None)
    args = parser.parse_args()
    run(top_n=args.top, agency=args.agency)
