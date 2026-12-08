"""Lead-lag check: do YouTube view changes come before Spotify stream changes?

Run: python -m src.leadlag   (reads the database, writes nothing)

Depends on: pandas, psycopg, src.db, src.breakout (_frame); tables fact_chart_daily, fact_video_daily, dim_date.
Used by: run by hand.
"""
import sys

import pandas as pd
import psycopg

from src import db
from src.breakout import _frame

MAX_LAG = 7
MIN_DAYS = 7    # distinct view-change days a lag needs
MIN_PAIRS = 30


def _daily(frame, column):
    """Return a date x track_key table of `column` with every calendar day present.

    Args: frame, non-empty DataFrame (date, track_key, column). Missing days become NaN rows,
    so shift(1) always means the previous calendar day. Returns a float DataFrame.
    """
    wide = frame.pivot(index="date", columns="track_key", values=column).astype(float)
    wide.index = pd.to_datetime(wide.index)
    return wide.asfreq("D")


def _demean(wide):
    """Subtract each date's mean across tracks, removing market-wide day effects. Returns a DataFrame."""
    return wide.sub(wide.mean(axis=1), axis=0)


def lead_lag(chart, videos):
    """Correlate view changes on day d with stream changes on day d+k, k = 0..MAX_LAG. Pure.

    Args: chart, DataFrame (date, track_key, streams); videos, DataFrame (date, track_key,
    views) with cumulative views. Either may be empty. Returns a list of dicts
    {lag, pairs, days, enough, corr}; corr is a pooled Pearson r, or None when there is not
    enough data or a side is constant. Positive lag means YouTube leads.
    """
    streams = views = pd.DataFrame()
    if not chart.empty and not videos.empty:
        s = _daily(chart, "streams")
        streams = _demean(s / s.shift(1).where(s.shift(1) > 0) - 1)
        v = _daily(videos, "views").diff()  # cumulative totals to daily views
        views = _demean(v / v.shift(1).where(v.shift(1) > 0) - 1)

    results = []
    for lag in range(MAX_LAG + 1):
        later = streams.shift(-lag).reindex(index=views.index, columns=views.columns)
        x, y = views.to_numpy().ravel(), later.to_numpy().ravel()
        both = pd.notna(x) & pd.notna(y)
        days = int(both.reshape(views.shape).any(axis=1).sum()) if views.size else 0
        pairs = int(both.sum())
        enough = days >= MIN_DAYS and pairs >= MIN_PAIRS
        corr = None
        if enough:
            x, y = pd.Series(x[both]), pd.Series(y[both])
            # tolerance, not > 0: demeaning identical values can leave 1e-17 noise
            if x.std() > 1e-12 and y.std() > 1e-12:
                corr = float(x.corr(y))
        results.append({"lag": lag, "pairs": pairs, "days": days, "enough": enough, "corr": corr})
    return results


def main():
    """Read both fact tables and print the correlation per lag and the best lag.

    Returns nothing. Any failure exits with status 1 and a one-line message; database errors
    show only the server's message, since client-side ones can echo the connection string.
    """
    try:
        with db.connect() as conn:
            conn.read_only = True
            chart = _frame(conn, "SELECT d.date, f.track_key, f.streams "
                                 "FROM fact_chart_daily f JOIN dim_date d USING (date_key)")
            videos = _frame(conn, "SELECT d.date, f.track_key, f.views "
                                  "FROM fact_video_daily f JOIN dim_date d USING (date_key)")
        results = lead_lag(chart, videos)
        for r in results:
            if not r["enough"]:
                corr = "not enough data"
            else:
                corr = "none (constant series)" if r["corr"] is None else f"{r['corr']:+.3f}"
            print(f"lag {r['lag']}: pairs {r['pairs']}, days {r['days']}, correlation {corr}")
        positive = [r for r in results if r["corr"] is not None and r["corr"] > 0]
        if not any(r["enough"] for r in results):
            print("no best lag: no lag has enough data yet")
        elif not positive:
            print("no lead found: no positive correlation")
        else:
            best = max(positive, key=lambda r: r["corr"])
            note = "YouTube leads" if best["lag"] else "same day, no lead"
            print(f"best lag: {best['lag']} days ({note}), correlation {best['corr']:+.3f}")
        print("Correlation is not causation.")
    except psycopg.Error as e:
        sys.exit(f"leadlag failed: {type(e).__name__}: "
                 f"{e.diag.message_primary or 'connection or client error (details hidden)'}")
    except Exception as e:
        sys.exit(f"leadlag failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
