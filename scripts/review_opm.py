"""Relabel a staging CSV with the current OPM rule and write data/opm_review.csv.

Run: .venv/bin/python -m scripts.review_opm [staging.csv]   (default: the newest one)
No kworb or YouTube requests: songs come from the CSV; only the OPM columns change.
Depends on: src.opm (MusicBrainz and Groq, cached), src.daily (CSV writer).
"""
import csv
import sys
from collections import Counter
from pathlib import Path

from src import daily, opm

OUT = opm.DATA / "opm_review.csv"
COLS = ["artist", "track", "label", "opm_verified", "reason", "artist_verdict", "language_verdict", "mb_evidence", "flag"]


def mb_text(mb):
    """One-cell summary of a MusicBrainz evidence dict; "" if there is none (None)."""
    if not mb:
        return ""
    return f"{mb['mb_name']}; country={mb['country'] or '-'}; area={mb['area'] or '-'}; matches={mb.get('n_matches') or '-'}"


def main():
    """Relabel the staging CSV in place, write the review CSV and print counts before and after.

    Raises FileNotFoundError if the given file is missing, IndexError if there is no staging CSV.
    """
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(daily.STAGING_DIR.glob("*.csv"))[-1]
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    before = Counter(r["is_opm"] for r in rows)
    labels = opm.label_songs((r["artist"], r["track"]) for r in rows)
    review = []
    for r in rows:
        s = labels[r["artist"], r["track"]]
        r.update(is_opm=s["label"], opm_verified=s["verified"], opm_reason=s["reason"], language=s["language"])
        review.append({"artist": r["artist"], "track": r["track"], "label": s["label"], "opm_verified": s["verified"], "reason": s["reason"],
                       "artist_verdict": s["artist_verdict"], "language_verdict": s["language"],
                       "mb_evidence": mb_text(s["mb"]), "flag": s["flag"]})
    daily.save_csv(rows, path)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(review)
    print(f"before: {dict(before)}")
    print(f"after:  {dict(Counter(r['is_opm'] for r in rows))}")
    print(f"flagged: {sum(r['flag'] != 'ok' for r in review)}; wrote {path} and {OUT}")


if __name__ == "__main__":
    main()
