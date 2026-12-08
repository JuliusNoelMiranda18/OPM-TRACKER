"""Daily collection run: PH chart -> YouTube ids and stats -> OPM labels -> staging CSV.

Run: python -m src.daily --dry-run   (writes data/staging/<chart date>.csv; DB loading is Stage 2).

Depends on: src.kworb, src.youtube, src.opm; data/cache/video_ids.json (read),
data/cache/search_budget.json (searches already spent in the current quota day).
Used by: run by hand now; daily.yml from Stage 2.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from src import kworb, opm, youtube

DATA = Path(__file__).resolve().parent.parent / "data"
STAGING_DIR = DATA / "staging"
BUDGET_FILE = DATA / "cache" / "search_budget.json"  # {"day": quota day, "searched": n}
MAX_SEARCHES = 90  # margin under the search.list limit of 100 calls/day
YT_COLS = ("video_id", "views", "likes", "comments", "collected_at")
COLS = ("date", "rank", "track", "artist", "spotify_id", "streams", "days_on_chart",
        "video_id", "views", "likes", "comments", "is_opm", "opm_verified", "opm_reason", "language", "collected_at")


def video_ids_within_budget(chart):
    """Get video ids: all cached ones, plus searches for what is left of today's 90.

    Args: chart, rows from kworb.fetch_daily_chart(). Returns {spotify_id: video_id}.
    Rows without a spotify_id are left out (they would share one cache key).
    The 90 is per YouTube quota day (resets at midnight Pacific), not per run, so
    reruns cannot add up past it. Searches are counted BEFORE they are made, so a
    crash or quota stop over-counts rather than under-counts. Searches made outside
    this function (other scripts) are not counted; get_video_ids stops on quotaExceeded.
    Raises requests.HTTPError on any other YouTube error.
    """
    cache = (json.loads(youtube.CACHE_FILE.read_text(encoding="utf-8"))
             if youtube.CACHE_FILE.exists() else {})
    day = str(datetime.now(ZoneInfo("America/Los_Angeles")).date())
    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8")) if BUDGET_FILE.exists() else {}
    spent = budget.get("searched", 0) if budget.get("day") == day else 0

    songs = [r for r in chart if r["spotify_id"]]
    new = [s for s in songs if s["spotify_id"] not in cache]  # chart order: best ranks first
    allowed = new[:max(MAX_SEARCHES - spent, 0)]
    BUDGET_FILE.parent.mkdir(parents=True, exist_ok=True)
    BUDGET_FILE.write_text(json.dumps({"day": day, "searched": spent + len(allowed)}), encoding="utf-8")
    if len(new) > len(allowed):
        print(f"search cap: {len(new) - len(allowed)} uncached songs left for a later day")
    return youtube.get_video_ids([s for s in songs if s["spotify_id"] in cache] + allowed)


def save_csv(rows, path):
    """Write the day's rows, keeping values an earlier run of the same date already had.

    Args: rows, dicts with COLS keys; path, the CSV file. Returns nothing; updates rows in place.
    If a row has no views now but the existing file does, the old YouTube columns
    (including collected_at, so it stays truthful) are kept. OPM columns are never
    carried over: they are recomputed from cached answers, so an old label cannot
    outlive a rule or override change. Songs are matched by (artist, track).
    Written to a temp file first, so a crash cannot truncate the old CSV.
    """
    old = {}
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            old = {(r["artist"], r["track"]): r for r in csv.DictReader(f)}
    for row in rows:
        prev = old.get((row["artist"], row["track"]))
        if not prev:
            continue
        if row["views"] is None and (prev["views"] or not row["video_id"]):
            row.update({k: prev[k] for k in YT_COLS})
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def main():
    """Collect today's chart, print the top 5 and save everything to the staging CSV.

    Reads --dry-run from the command line; without it, exits with a message (no DB yet).
    Returns nothing. Source errors (kworb, YouTube) propagate and nothing is saved;
    a failed MusicBrainz or Groq call just leaves songs "unknown". collected_at is the UTC time
    of the stats fetch (YouTube totals are as of then, not the chart date).
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    if not parser.parse_args().dry_run:
        sys.exit("Only --dry-run works for now: database loading is Stage 2.")

    chart = kworb.fetch_daily_chart()
    ids = video_ids_within_budget(chart)
    stats = youtube.fetch_stats(list(ids.values()))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    labels = opm.label_songs((r["artist"], r["track"]) for r in chart)

    rows = []
    for r in chart:
        vid = ids.get(r["spotify_id"])
        song = labels[r["artist"], r["track"]]
        rows.append({**r, "video_id": vid, **stats.get(vid, dict.fromkeys(("views", "likes", "comments"))),
                     "is_opm": song["label"], "opm_verified": song["verified"], "opm_reason": song["reason"], "language": song["language"],
                     "collected_at": now})
    path = STAGING_DIR / f"{chart[0]['date']}.csv"
    save_csv(rows, path)

    for r in rows[:5]:
        print(f"{r['rank']}. {r['track']} - {r['artist']} | streams {r['streams']} | "
              f"views {r['views'] or '-'} | {r['is_opm']} ({'verified' if r['opm_verified'] else 'unverified'})")
    print(f"saved {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
