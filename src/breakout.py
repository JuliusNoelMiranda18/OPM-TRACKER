"""Weekly breakout detection: flag chart songs on the latest chart date and store them in `breakouts`.

Run: python -m src.breakout             (flag and write)
     python -m src.breakout --dry-run   (print only; reads the database, writes nothing)

Depends on: pandas, psycopg, src.db; view v_chart_movement, tables fact_video_daily, dim_date, breakouts.
Used by: run by hand; weekly (planned).
"""
import argparse
import sys
from datetime import timedelta

import pandas as pd
import psycopg

from src import db

Z = 2.0                 # growth test: growth_z must be above this
CLIMB = 20              # rank test: places climbed in 7 days, at least this
LONG_BASELINE = 28      # calendar days, used once the stored growth values reach back that far
SHORT_BASELINE = 21
MIN_VALUES = 14         # growth values a track needs inside its baseline
YT_MIN_DATES = 8        # distinct video dates before the YouTube condition applies

INSERT_SQL = """
INSERT INTO breakouts (week_start, track_key, reason, growth_z, rank_change_7d,
                       yt_views_change_7d, yt_check_applied, baseline_days, judged_date)
VALUES (%(week_start)s, %(track_key)s, %(reason)s, %(growth_z)s, %(rank_change_7d)s,
        %(yt_views_change_7d)s, %(yt_check_applied)s, %(baseline_days)s, %(judged_date)s)
ON CONFLICT (week_start, track_key) DO UPDATE SET reason = excluded.reason, growth_z = excluded.growth_z,
    rank_change_7d = excluded.rank_change_7d, yt_views_change_7d = excluded.yt_views_change_7d,
    yt_check_applied = excluded.yt_check_applied, baseline_days = excluded.baseline_days,
    judged_date = excluded.judged_date
"""


def _views_change(videos):
    """Return how much each track's daily views rose over 6 days, as of the latest video date.

    Args: videos, DataFrame (date, track_key, views) of cumulative counts. Returns a Series
    indexed by track_key: (views[D] - views[D-1]) - (views[D-6] - views[D-7]), where D is the
    latest date of any track. NaN or absent when one of those four exact dates is missing.
    """
    latest = videos["date"].max()

    def on(days_back):
        day = videos[videos["date"] == latest - timedelta(days=days_back)]
        return day.set_index("track_key")["views"].astype(float)

    return (on(0) - on(1)) - (on(6) - on(7))


def flag_breakouts(chart, videos, z=Z, climb=CLIMB):
    """Flag the breakout songs of the latest chart date. Pure: no database access.

    Args: chart, DataFrame of v_chart_movement rows (date, track_key, track, artist, rank,
    opm_label, opm_verified, rank_change_7d, stream_growth_7d; dates as datetime.date);
    videos, DataFrame (date, track_key, views) of fact_video_daily; z and climb, thresholds.
    Returns (info, flags): info has judged, week_start, baseline_days, yt_check_applied;
    flags is a list of dicts in rank order with the breakouts columns plus artist, track,
    rank, growth and verified_opm. Raises ValueError if chart is empty.
    The baseline is the track's own non-null growth values (backfill included) in the
    N days before the judged day. To judge an earlier day, pass both frames cut at that day.
    """
    if chart.empty:
        raise ValueError("no chart rows to judge")
    judged = chart["date"].max()
    history = chart[chart["stream_growth_7d"].notna() & (chart["date"] < judged)]
    long_ready = not history.empty and history["date"].min() <= judged - timedelta(days=LONG_BASELINE)
    days = LONG_BASELINE if long_ready else SHORT_BASELINE
    window = history[history["date"] >= judged - timedelta(days=days)]
    baseline = window.groupby("track_key")["stream_growth_7d"].agg(["count", "mean", "std", "min", "max"])

    apply_yt = videos["date"].nunique() >= YT_MIN_DATES
    changes = _views_change(videos) if apply_yt else None
    info = {"judged": judged, "week_start": judged - timedelta(days=judged.weekday()),
            "baseline_days": days, "yt_check_applied": apply_yt}

    flags = []
    for r in chart[chart["date"] == judged].sort_values("rank").itertuples():
        growth_z = None
        if r.track_key in baseline.index and pd.notna(r.stream_growth_7d):
            b = baseline.loc[r.track_key]
            # max > min, not std > 0: identical values can give a std of 1e-17 and a huge z
            if b["count"] >= MIN_VALUES and b["max"] > b["min"]:
                growth_z = float((r.stream_growth_7d - b["mean"]) / b["std"])
        by_growth = growth_z is not None and growth_z > z
        rank_change = int(r.rank_change_7d) if pd.notna(r.rank_change_7d) else None
        if not (by_growth or (rank_change is not None and rank_change >= climb)):
            continue
        yt_change = None
        if apply_yt:
            change = changes.get(r.track_key)
            if change is None or not change > 0:  # `not >` also rejects NaN
                continue
            yt_change = int(change)
        flags.append({
            "week_start": info["week_start"], "judged_date": judged, "track_key": int(r.track_key),
            "reason": "growth_z" if by_growth else "rank_climb", "growth_z": growth_z,
            "rank_change_7d": rank_change, "yt_views_change_7d": yt_change,
            "yt_check_applied": apply_yt, "baseline_days": days,
            "artist": r.artist, "track": r.track, "rank": int(r.rank),
            "growth": float(r.stream_growth_7d) if pd.notna(r.stream_growth_7d) else None,
            "verified_opm": bool(r.opm_label == "opm" and r.opm_verified is True),
        })
    return info, flags


def _frame(conn, query):
    """Run a SELECT and return it as a DataFrame with the query's column names. Raises psycopg.Error."""
    cur = conn.execute(query)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def write(conn, week_start, flags):
    """Replace one week's breakouts in a single transaction, so reruns are safe.

    Args: conn, from db.connect(); week_start, the Monday; flags, from flag_breakouts
    (may be empty, which clears the week). Returns nothing. Raises psycopg.Error and rolls back.
    Deleting first drops songs that no longer qualify, which an upsert alone would keep.
    """
    with conn.transaction():
        conn.execute("DELETE FROM breakouts WHERE week_start = %s", (week_start,))
        if flags:
            conn.cursor().executemany(INSERT_SQL, flags)


def main():
    """Read the data, flag, print and (without --dry-run) store the week's breakouts.

    Returns nothing. Any failure exits with status 1 and a one-line message; database errors
    show only the server's message, since client-side ones can echo the connection string.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    dry_run = parser.parse_args().dry_run

    try:
        with db.connect() as conn:
            chart = _frame(conn, "SELECT date, track_key, track, artist, rank, opm_label, opm_verified, "
                                 "rank_change_7d, stream_growth_7d FROM v_chart_movement")
            videos = _frame(conn, "SELECT d.date, f.track_key, f.views "
                                  "FROM fact_video_daily f JOIN dim_date d USING (date_key)")
            info, flags = flag_breakouts(chart, videos)
            print(f"judged {info['judged']} (week of {info['week_start']}), "
                  f"baseline {info['baseline_days']} days, "
                  f"YouTube check {'applied' if info['yt_check_applied'] else 'skipped'}")
            for f in flags:
                growth = "-" if f["growth"] is None else f"{f['growth']:+.1%}"
                z = "-" if f["growth_z"] is None else f"{f['growth_z']:.2f}"
                climbed = "-" if f["rank_change_7d"] is None else f"{f['rank_change_7d']:+d}"
                print(f"{f['reason']}: {f['artist']} - {f['track']} | rank {f['rank']} | growth {growth} | "
                      f"z {z} | climb {climbed}{' | verified OPM' if f['verified_opm'] else ''}")
            print(f"{len(flags)} flagged")
            if dry_run:
                print("dry run: nothing written")
            else:
                write(conn, info["week_start"], flags)
                print(f"stored {len(flags)} rows for week {info['week_start']}")
    except psycopg.Error as e:
        sys.exit(f"breakout failed: {type(e).__name__}: "
                 f"{e.diag.message_primary or 'connection or client error (details hidden)'}")
    except Exception as e:
        sys.exit(f"breakout failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
