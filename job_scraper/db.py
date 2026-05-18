import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "jobs.db")


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS seen_jobs (
                url  TEXT PRIMARY KEY,
                seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def filter_new(urls: list[str]) -> set[str]:
    """Return the subset of urls not yet in seen_jobs."""
    if not urls:
        return set()
    with _connect() as conn:
        placeholders = ",".join("?" * len(urls))
        rows = conn.execute(
            f"SELECT url FROM seen_jobs WHERE url IN ({placeholders})", urls
        ).fetchall()
    already_seen = {r[0] for r in rows}
    return set(urls) - already_seen


def mark_seen(urls: list[str]) -> None:
    if not urls:
        return
    with _connect() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO seen_jobs (url) VALUES (?)",
            [(u,) for u in urls],
        )


def reset_seen() -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM seen_jobs")
