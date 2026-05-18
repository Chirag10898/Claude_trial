"""
Custom scrapers for LinkedIn and Indeed — Python 3.9 compatible.

Both sites have bot detection; results may be empty if you're rate-limited.
For more reliable scraping, upgrade to Python 3.10+ and install python-jobspy.
"""

import re
import time
import random
import urllib.parse
from datetime import date, timedelta

import requests
from bs4 import BeautifulSoup

# ── Language detection ────────────────────────────────────────────────────────

_LANGUAGE_RE = re.compile(
    r"\b(English|Mandarin|Chinese|Malay|Tamil|Japanese|Korean|French|German|"
    r"Spanish|Hindi|Arabic|Bahasa|Portuguese|Russian|Dutch|Italian|Vietnamese|"
    r"Thai|Indonesian|bilingual|trilingual|multilingual)\b",
    re.IGNORECASE,
)


def _extract_languages(text: str) -> str:
    if not text:
        return ""
    found = {m.group(0).capitalize() for m in _LANGUAGE_RE.finditer(text)}
    return ", ".join(sorted(found))


# ── Helpers ───────────────────────────────────────────────────────────────────

_COUNTRY_MAP = {
    "singapore": "singapore",
    " sg,": "singapore",
    "united kingdom": "uk",
    " uk,": "uk",
    "australia": "australia",
    "canada": "canada",
    "india": "india",
    "germany": "germany",
    "france": "france",
    "japan": "japan",
}

_INDEED_DOMAIN = {
    "singapore": "sg.indeed.com",
    "uk": "uk.indeed.com",
    "australia": "au.indeed.com",
    "canada": "ca.indeed.com",
    "india": "in.indeed.com",
    "germany": "de.indeed.com",
    "france": "fr.indeed.com",
}


def _detect_country(location: str) -> str:
    loc = location.lower()
    for key, country in _COUNTRY_MAP.items():
        if key in loc:
            return country
    return "usa"


def _new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
    })
    return s


def _relative_date(text: str) -> str:
    """Convert 'X days ago' style strings to YYYY-MM-DD. Returns as-is if unrecognised."""
    text = text.strip().lower()
    today = date.today()
    if "today" in text or "just posted" in text or "hour" in text:
        return str(today)
    m = re.search(r"(\d+)\s+day", text)
    if m:
        return str(today - timedelta(days=int(m.group(1))))
    m = re.search(r"(\d+)\s+week", text)
    if m:
        return str(today - timedelta(weeks=int(m.group(1))))
    m = re.search(r"(\d+)\s+month", text)
    if m:
        return str(today - timedelta(days=int(m.group(1)) * 30))
    return text  # leave as-is (already a date, or unrecognised)


def _pause():
    time.sleep(random.uniform(1.5, 3.0))


# ── LinkedIn ──────────────────────────────────────────────────────────────────

def _parse_linkedin_page(html: str, fallback_location: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")

    cards = soup.find_all("li", class_=re.compile(r"result-card|jobs-search__result"))
    if not cards:
        cards = soup.select("ul.jobs-search__results-list > li")
    if not cards:
        cards = soup.find_all("div", class_=re.compile(r"base-card"))

    jobs = []
    for card in cards:
        title_el   = card.find(["h3", "h2"], class_=re.compile(r"base-search-card__title|result-card__title"))
        company_el = card.find(["h4", "a"],  class_=re.compile(r"base-search-card__subtitle|result-card__subtitle"))
        loc_el     = card.find("span", class_=re.compile(r"job-search-card__location|result-card__location"))
        date_el    = card.find("time")
        link_el    = card.find("a", class_=re.compile(r"base-card__full-link|result-card__full-card-link"))

        title   = title_el.get_text(strip=True)   if title_el   else ""
        company = company_el.get_text(strip=True)  if company_el else ""
        loc     = loc_el.get_text(strip=True)      if loc_el     else fallback_location
        posted  = date_el.get("datetime", "")[:10] if date_el    else ""
        job_url = (link_el.get("href") or "").split("?")[0] if link_el else ""

        if not (title and job_url):
            continue

        jobs.append({
            "title":       title,
            "company":     company,
            "location":    loc,
            "salary":      "",
            "salary_min":  0.0,
            "url":         job_url,
            "date_posted": posted,
            "languages":   _extract_languages(card.get_text(" ", strip=True)),
            "site":        "linkedin",
        })
    return jobs


def _scrape_linkedin(keywords: str, location: str, limit: int) -> list[dict]:
    q = urllib.parse.quote_plus(keywords)
    l = urllib.parse.quote_plus(location)
    session = _new_session()
    all_jobs: list[dict] = []

    # LinkedIn returns 25 results per page; paginate until we hit `limit`
    for start in range(0, limit, 25):
        url = (
            f"https://www.linkedin.com/jobs/search/"
            f"?keywords={q}&location={l}&sortBy=DD&f_TPR=r604800&start={start}"
        )
        try:
            resp = session.get(url, timeout=20)
            resp.raise_for_status()
        except Exception:
            break

        page_jobs = _parse_linkedin_page(resp.text, location)
        all_jobs.extend(page_jobs)

        if len(page_jobs) < 25:
            break  # fewer than a full page means no more results
        if len(all_jobs) >= limit:
            break

        _pause()  # be polite between pages

    return all_jobs[:limit]


# ── Indeed ────────────────────────────────────────────────────────────────────

def _scrape_indeed(keywords: str, location: str, limit: int) -> list[dict]:
    country = _detect_country(location)
    domain  = _INDEED_DOMAIN.get(country, "www.indeed.com")

    q = urllib.parse.quote_plus(keywords)
    l = urllib.parse.quote_plus(location)
    url = f"https://{domain}/jobs?q={q}&l={l}&sort=date&fromage=7"

    session = _new_session()
    try:
        # Grab homepage first to pick up cookies
        session.get(f"https://{domain}", timeout=10)
        _pause()
        resp = session.get(url, timeout=20)
        resp.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    jobs = []

    # Selectors that have been stable across recent Indeed versions
    cards = soup.find_all(lambda tag: tag.get("data-jk"))
    if not cards:
        cards = soup.select("div.job_seen_beacon, div.jobsearch-SerpJobCard")

    for card in cards[:limit]:
        # Title + URL
        title_el  = card.find(["h2", "h3"], class_=re.compile(r"jobTitle|job-title"))
        title_link = title_el.find("a") if title_el else None
        title   = title_link.get_text(strip=True) if title_link else (title_el.get_text(strip=True) if title_el else "")
        href    = title_link.get("href", "") if title_link else ""
        job_url = f"https://{domain}{href}" if href.startswith("/") else href

        # Company
        company_el = (
            card.find(attrs={"data-testid": "company-name"})
            or card.find(class_=re.compile(r"companyName"))
        )
        company = company_el.get_text(strip=True) if company_el else ""

        # Location
        loc_el = (
            card.find(attrs={"data-testid": "text-location"})
            or card.find(class_=re.compile(r"companyLocation"))
        )
        loc = loc_el.get_text(strip=True) if loc_el else location

        # Salary
        sal_el = card.find(
            attrs={"data-testid": re.compile(r"salary|compensation", re.I)}
        ) or card.find(class_=re.compile(r"salary|compensation", re.I))
        salary = sal_el.get_text(strip=True) if sal_el else ""

        # Try to extract a numeric min for filtering
        salary_min = 0.0
        sal_num = re.search(r"[\d,]+", salary.replace(",", ""))
        if sal_num:
            try:
                salary_min = float(sal_num.group(0).replace(",", ""))
            except ValueError:
                pass

        # Date
        date_el = card.find(
            attrs={"data-testid": re.compile(r"[Dd]ate")}
        ) or card.find(class_=re.compile(r"\bdate\b"))
        posted = _relative_date(date_el.get_text(strip=True)) if date_el else ""

        # Snippet for language detection
        snippet_el = card.find(class_=re.compile(r"job-snippet|summary|jobCardShelfContainer"))
        snippet = snippet_el.get_text(" ", strip=True) if snippet_el else card.get_text(" ", strip=True)

        if not title:
            continue

        jobs.append({
            "title":      title,
            "company":    company,
            "location":   loc,
            "salary":     salary,
            "salary_min": salary_min,
            "url":        job_url,
            "date_posted": posted,
            "languages":  _extract_languages(snippet),
            "site":       "indeed",
        })

    return jobs


# ── Public API ────────────────────────────────────────────────────────────────

def _date_sort_key(job: dict) -> str:
    d = job.get("date_posted", "")
    # YYYY-MM-DD strings sort correctly lexicographically; unknown dates sink to bottom
    return d if re.match(r"\d{4}-\d{2}-\d{2}", d) else "0000-00-00"


def search_jobs(keywords: str, location: str, results_wanted: int = 50) -> list[dict]:
    all_rows: list[dict] = []

    # LinkedIn paginates in 25-job pages; ask for the full results_wanted from it.
    # Indeed supplements with whatever it can return (often blocked, so LinkedIn is primary).
    for scrape_fn, limit in (
        (_scrape_linkedin, results_wanted),
        (_scrape_indeed,   results_wanted // 2),
    ):
        try:
            all_rows.extend(scrape_fn(keywords, location, limit))
        except Exception:
            pass

    # Deduplicate by URL within this batch
    seen: set[str] = set()
    unique: list[dict] = []
    for job in all_rows:
        if job["url"] and job["url"] not in seen:
            seen.add(job["url"])
            unique.append(job)

    # Newest first; jobs with no parseable date fall to the bottom
    unique.sort(key=_date_sort_key, reverse=True)

    return unique[:results_wanted]
