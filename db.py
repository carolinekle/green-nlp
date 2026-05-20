import sqlite3

DB_PATH = "data/epa_tracker.db"

def get_conn():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY,
            csv_row INTEGER UNIQUE,
            agency TEXT,
            page_name TEXT,
            url TEXT,
            date_found TEXT,
            access_change INTEGER,
            substance_change INTEGER,
            brief_description TEXT,
            topic_1 TEXT,
            topic_2 TEXT,
            before_wayback_url TEXT,
            after_wayback_url TEXT,
            before_text TEXT,
            after_text TEXT,
            before_links TEXT,
            after_links TEXT,
            before_word_count INTEGER,
            after_word_count INTEGER,
            fetch_status TEXT,
            fetch_notes TEXT,
            fetched_at TEXT
        )
    """)
    conn.commit()
    conn.close()
    print(f"DB initialized at {DB_PATH}")

if __name__ == "__main__":
    init_db()
