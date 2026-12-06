"""kworb.net scrapers: the Spotify Philippines daily chart and per-track history pages.

Two jobs:
  1. fetch_daily_chart(): today's PH top-200 (rank, song, artist, streams) from one page.
  2. fetch_history(): ~30 days of past PH rank/streams per song, from each song's own page.
     _parse_daily_ph() is its helper that reads one saved track page.

Depends on: requests (download pages), beautifulsoup4 (read the HTML tables). No project imports.
Used by: daily (Stage 1.5) for the chart; a one-off backfill run for fetch_history.
"""
import re
import time
from datetime import date, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup

URL = "https://kworb.net/spotify/country/ph_daily.html"   # the PH daily chart page
HEADERS = {"User-Agent": "opm-breakout-tracker/0.1"}      # generic UA, no personal info
TRACK_URL = "https://kworb.net/spotify/track/{}.html"     # {} = a song's 22-char Spotify id
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"  # saved track pages (cache)


def fetch_daily_chart():
    """Scrape the PH daily chart.

    Makes one GET (15 s timeout). Takes no arguments. Returns a list of dicts
    {date, rank, track, artist, spotify_id, streams, days_on_chart}, one per chart row.
    Raises requests.HTTPError on a non-200 response and ValueError if the chart
    date or table is missing. The date is read from the page text, never the clock;
    the table is found by header text. spotify_id is None if a row has no track link.
    """
    # Download the page; raise_for_status() turns any non-200 into an exception (never scrape an error page).
    r = requests.get(URL, headers=HEADERS, timeout=15)
    r.raise_for_status()
    r.encoding = "utf-8"  # kworb sends no charset; requests would guess ISO-8859-1 and garble "ADÉLA"
    soup = BeautifulSoup(r.text, "html.parser")

    # The chart date comes from the page heading ("Daily Chart - Philippines - 2026/12/04").
    # kworb lags ~2 days behind the clock, so using today's date would label rows wrongly.
    m = re.search(r"Daily Chart\s*-\s*Philippines\s*-\s*(\d{4})/(\d{2})/(\d{2})", soup.get_text(" "))
    if not m:
        raise ValueError("chart date not found on page")
    chart_date = date(*map(int, m.groups()))

    # Find the chart table by its "Artist and Title" header, not by position, so layout changes don't break it.
    table = next((t for t in soup.find_all("table")
                  if any(th.get_text(strip=True) == "Artist and Title" for th in t.find_all("th"))), None)
    if table is None:
        raise ValueError("chart table not found")
    # Look up each column's index from the header row so we read cells by name, not by fixed number.
    cols = [th.get_text(strip=True) for th in table.find("tr").find_all("th")]
    i_pos, i_days, i_title, i_streams = (cols.index(c) for c in ("Pos", "Days", "Artist and Title", "Streams"))

    rows = []
    for tr in table.find_all("tr"):
        tds = tr.find_all("td")
        if not tds:  # the header row has <th>, no <td>: skip it
            continue
        # One cell holds "Artist - Title" as two links. Reading the links is safer than splitting on " - "
        # because titles can contain " - " themselves.
        cell = tds[i_title]
        artist_a = cell.find("a", href=re.compile(r"artist/"))
        track_a = cell.find("a", href=re.compile(r"track/"))
        if artist_a and track_a:
            artist, track = artist_a.get_text(strip=True), track_a.get_text(strip=True)
            # The track link ends in <spotify_id>.html: that id is the join key to every other table.
            spotify_id = re.search(r"track/(\w+)\.html", track_a["href"]).group(1)
        else:
            # Fallback when a row has no links: split the plain text at the first " - "; no id available.
            artist, _, track = cell.get_text(" ", strip=True).partition(" - ")
            spotify_id = None
        rows.append({
            "date": chart_date,
            "rank": int(tds[i_pos].get_text(strip=True)),
            "track": track,
            "artist": artist,
            "spotify_id": spotify_id,
            "streams": int(tds[i_streams].get_text(strip=True).replace(",", "")),  # "184,852" -> 184852
            "days_on_chart": int(tds[i_days].get_text(strip=True)),  # kworb's own count, taken as-is
        })
    return rows


def _parse_daily_ph(html):
    """Parse the daily table of a track page into [(date, rank, streams), ...].

    Args: html, the page source. Returns one tuple per day the song charted in PH
    (`--` days are skipped). Raises ValueError if no daily table is found.
    The daily table is the Date/PH table with the smallest median gap between
    consecutive date rows, accepted only if that median is <= 2 days (weekly is 7).
    Median, not first pair, so sparse rows of old re-entering songs still match.
    A table with exactly one date row (brand-new entry) counts as daily (gap 0).
    Non-date rows such as Total/Peak are ignored. Weekly table is out of scope.
    """
    candidates = []  # (median gap in days, rows) per Date/PH table
    for t in BeautifulSoup(html, "html.parser").find_all("table"):
        # Candidate table = one whose header has both a "Date" and a "PH" column.
        cols = [th.get_text(strip=True) for th in t.find("tr").find_all("th")]
        if not {"Date", "PH"} <= set(cols):
            continue
        i_date, i_ph = cols.index("Date"), cols.index("PH")
        rows = []  # (date, raw PH cell text) for every row that has a real date
        for tr in t.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) <= max(i_date, i_ph):  # too short to hold our columns
                continue
            # Keep only rows whose first cell is a date like 2026/12/04; this drops "Total" and "Peak" rows.
            m = re.fullmatch(r"(\d{4})/(\d{2})/(\d{2})", tds[i_date].get_text(strip=True))
            if m:
                rows.append((date(*map(int, m.groups())), tds[i_ph].get_text(strip=True)))
        if not rows:
            continue
        # One row = song charted a single day; a weekly table can't hold it, so call it daily (gap 0).
        gaps = sorted(abs((a[0] - b[0]).days) for a, b in zip(rows, rows[1:])) or [0]
        candidates.append((gaps[len(gaps) // 2], rows))  # median gap in days
    # Daily table = smallest median gap; weekly is ~7, so > 2 means no daily table.
    if not candidates or min(candidates, key=lambda c: c[0])[0] > 2:
        raise ValueError("daily table not found")
    out = []
    for d, cell in min(candidates, key=lambda c: c[0])[1]:
        # A charting day looks like "82(184,852)" = rank 82, 184,852 streams.
        m = re.fullmatch(r"(\d+)\(([\d,]+)\)", cell)
        if m:  # "--" doesn't match: not charting that day
            out.append((d, int(m.group(1)), int(m.group(2).replace(",", ""))))
    return out


def fetch_history(chart_rows, limit=None):
    """Backfill ~30 days of PH daily rank/streams from each song's track page.

    Args: chart_rows, the list from fetch_daily_chart(); limit, optional int to
    only process the first N distinct songs (for a small test run).
    Returns a list of {date, rank, track, artist, spotify_id, streams, source="backfill"}.
    Only rows with date >= chart date - 30 days are kept (chart date = the date in
    chart_rows, not the clock): older rows of re-entering songs come from earlier
    chart runs and their sparse gaps would distort baselines.
    Pages are cached in data/raw/<spotify_id>.html: a cached page makes no request;
    a fetched one is parsed first, then saved (so an unparsable page is never
    cached), then we sleep 3 s before the next request.
    Raises requests.HTTPError on the first non-200 response (saved pages stay, so a
    rerun resumes) and ValueError if a page has no daily table. Rows without a
    spotify_id are skipped. Weekly table is out of scope for now. One request at a time.
    """
    # Reduce the chart to one entry per song (keyed by spotify_id) and skip rows with no id.
    songs = {}
    for r in chart_rows:
        if r["spotify_id"]:
            songs.setdefault(r["spotify_id"], r)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    cutoff = chart_rows[0]["date"] - timedelta(days=30) if chart_rows else None
    for sid, r in list(songs.items())[:limit]:  # limit=None -> all songs
        f = RAW_DIR / f"{sid}.html"
        if f.exists():
            # Cache hit: read the saved page, no network, no wait. This makes reruns cheap and resumable.
            parsed = _parse_daily_ph(f.read_text(encoding="utf-8"))
        else:
            # Cache miss: one polite request, stop at the first error. Parse before saving so a bad page is never cached.
            resp = requests.get(TRACK_URL.format(sid), headers=HEADERS, timeout=15)
            resp.raise_for_status()
            resp.encoding = "utf-8"  # kworb sends no charset; requests would guess ISO-8859-1
            parsed = _parse_daily_ph(resp.text)
            f.write_text(resp.text, encoding="utf-8")
            time.sleep(3)
        # Attach the song's name/artist from the chart row; drop rows older than the 30-day window.
        for d, rank, streams in parsed:
            if d < cutoff:
                continue
            out.append({"date": d, "rank": rank, "track": r["track"], "artist": r["artist"],
                        "spotify_id": sid, "streams": streams, "source": "backfill"})
    return out
