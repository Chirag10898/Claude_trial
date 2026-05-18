# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project: Job Scraper

A Flask web app that scrapes LinkedIn and Indeed job listings, deduplicates across runs, and presents results in a filterable table with CSV export.

### Running the app

```bash
cd job_scraper
python3 -m pip install -r requirements.txt   # first time only
python3 app.py
# Open http://localhost:5001 in your browser
```

### Python version note

The scraper uses `requests` + `BeautifulSoup4` (Python 3.9 compatible). If you upgrade to **Python 3.10+**, you can switch to `python-jobspy` for more robust scraping of both sites — replace the scraper logic in `scraper.py` with jobspy's `scrape_jobs()` call (see the comment at the top of that file).

## Architecture

```
job_scraper/
├── app.py        # Flask routes: GET /, POST /search, POST /export, POST /reset
├── scraper.py    # LinkedIn + Indeed scrapers using requests/BeautifulSoup; language regex extraction
├── db.py         # SQLite (jobs.db) — seen_jobs table; filter_new(), mark_seen(), reset_seen()
├── templates/
│   └── index.html  # Single-page UI; all filtering and CSV export done client-side in JS
└── static/
    └── style.css
```

**Data flow:** `/search` calls `search_jobs()` → scrapes both sites → `filter_new()` removes already-seen URLs → `mark_seen()` stores new URLs → returns JSON to the browser. The browser holds the full result set in memory and re-filters on every keypress without hitting the server.

**Deduplication key:** job URL. Stored persistently in `jobs.db` so seen jobs are excluded across browser sessions.

**Port:** 5001 (5000 is reserved by macOS AirPlay receiver).
