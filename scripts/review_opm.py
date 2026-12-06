"""Label every artist on today's PH chart and write data/opm_review.csv for manual review.

Run: .venv/bin/python -m scripts.review_opm
Depends on: src.kworb (one request), src.opm (MusicBrainz, 1 request/second, cached).
"""
import csv

from src import kworb, opm

OUT = opm.DATA / "opm_review.csv"
COLS = ["artist", "label", "source", "mb_name", "country", "area", "n_matches", "flag"]


def flag(row):
    """Review flag for one row, first match wins: "verified" (override); "check" if
    unknown, if n_matches > 1 (ambiguous same-name artists), or if not_opm with no
    country and no area; else "ok"."""
    if row["source"] == "override":
        return "verified"
    if row["label"] == "unknown" or (row["n_matches"] is not None and row["n_matches"] > 1) or (
            row["label"] == "not_opm" and not row["country"] and not row["area"]):
        return "check"
    return "ok"


def main():
    """Fetch the chart, label each distinct artist, write the CSV and print a summary."""
    # One kworb request; distinct artists, sorted.
    artists = sorted({r["artist"] for r in kworb.fetch_daily_chart()})
    rows = []
    for i, artist in enumerate(artists, 1):
        label = opm.is_opm(artist)  # "unknown" is not cached and has no evidence
        row = {**dict.fromkeys(COLS), **(opm.get_evidence(artist) or {}), "artist": artist, "label": label}
        row = {k: row[k] for k in COLS[:-1]}
        row["flag"] = flag(row)
        rows.append(row)
        if i % 25 == 0:
            print(f"{i}/{len(artists)} artists labelled")
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)
    # Summary: unknown counts as not OPM for the OPM list.
    counts = {k: sum(r["label"] == k for r in rows) for k in ("opm", "not_opm", "unknown")}
    check = [r["artist"] for r in rows if r["flag"] == "check"]
    print(f"opm={counts['opm']} not_opm={counts['not_opm']} unknown={counts['unknown']} check={len(check)}")
    print("OPM artists:", ", ".join(r["artist"] for r in rows if r["label"] == "opm"))
    print("Check artists:", ", ".join(check))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
