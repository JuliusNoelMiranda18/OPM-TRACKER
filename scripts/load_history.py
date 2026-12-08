"""One-time database load: every staging CSV as 'daily', then ~30 days of kworb backfill.

Run: .venv/bin/python -m scripts.load_history   (safe to repeat)

Depends on: src.db, src.kworb, src.opm; data/staging/*.csv, data/raw/ (page cache). No YouTube or Groq calls.
Used by: run by hand.
"""
import csv
import sys
from datetime import date

from src import db, kworb, opm
from src.daily import STAGING_DIR


def main():
    """Load the staging CSVs (oldest first), then the backfill for the newest chart's songs.

    Takes no arguments, returns nothing, prints one summary per load. The backfill is fetched
    before any write, so a kworb error (any non-200) stops with the database untouched.
    Uncached track pages are requested one at a time, 3 s apart. Raises on any load error;
    loads already committed stay.
    """
    days = {}
    for path in sorted(STAGING_DIR.glob("*.csv")):
        with path.open(encoding="utf-8", newline="") as f:
            days[path.name] = list(csv.DictReader(f))
    if not days:
        sys.exit("no staging CSVs found")
    newest = days[max(days)]
    history = kworb.fetch_history([{**r, "date": date.fromisoformat(r["date"])} for r in newest])

    with db.connect() as conn:
        for name, rows, source in [*((n, r, "daily") for n, r in days.items()), ("backfill", history, "backfill")]:
            run_id, loaded, issues = db.load(conn, rows, source, opm.artist_evidence(r["artist"] for r in rows))
            print(f"{name}: run {run_id}, {loaded} of {len(rows)} rows loaded, {len(issues)} dq entries")


if __name__ == "__main__":
    main()
