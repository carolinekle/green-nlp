# epa-nlp

Computational NLP analysis of federal environmental website changes documented
by EDGI's Federal Environmental Web Tracker.

## Setup

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Put the tracker CSV at `data/tracker.csv`.

## Usage

Test on 10 rows first:
```bash
python fetcher.py --limit 10
```

Run on substance changes only (recommended starting point):
```bash
python fetcher.py --substance-only
```

Run everything (slow — use on the old MacBook overnight):
```bash
python fetcher.py
```

## Project structure

```
epa-nlp/
├── data/
│   ├── tracker.csv        # EDGI dataset
│   └── epa_tracker.db     # SQLite output (created by fetcher)
├── logs/
│   └── fetcher.log
├── db.py                  # schema + connection helpers
├── fetcher.py             # fetch pipeline
└── requirements.txt
```

## What the fetcher does

For each row in the CSV:
1. Checks if already in DB — skips if yes (safe to rerun)
2. Fetches before/after URLs (Wayback Machine or EDGI API)
3. Strips HTML boilerplate with BeautifulSoup
4. Stores cleaned text, links, word counts, and fetch status in SQLite

Fetch status values:
- `success` — both before and after fetched
- `partial` — one of the two fetched
- `failed` — neither fetched (logged in fetch_notes)
