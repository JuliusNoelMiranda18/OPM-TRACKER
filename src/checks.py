"""Data-quality checks on chart rows before they are loaded.

Depends on: pandas only (no project imports, no network, no DB).
Used by: daily (Stage 2); db.py inserts the returned issues into dq_log.
"""
import pandas as pd

NUMBERS = ("rank", "streams", "days_on_chart", "views", "likes", "comments")


def _prepare(rows):
    """Normalize rows for comparison.

    Args: rows, a DataFrame or list of dicts with at least date, spotify_id, artist,
    track, streams; values may be strings or blanks.
    Returns a copy with blanks as missing, dates as datetime.date, numeric columns as
    numbers (non-numeric -> missing) and a "song_key" song identity (spotify_id, else artist+track).
    Raises ValueError on an unparsable date, KeyError on a missing column.
    """
    df = pd.DataFrame(rows).reset_index(drop=True).replace("", None)
    df["date"] = pd.to_datetime(df["date"].astype(str), format="ISO8601").dt.date
    for col in df.columns.intersection(NUMBERS):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["song_key"] = df["spotify_id"].astype(object).fillna(df["artist"].astype(str) + "\0" + df["track"].astype(str))
    return df


def _issue(check_name, rows_affected, severity, action, detail, table_name="fact_chart_daily"):
    """Build one issue dict with dq_log's columns (all but id and run_id). Returns the dict."""
    return {"check_name": check_name, "table_name": table_name, "rows_affected": int(rows_affected),
            "severity": severity, "action": action, "detail": detail}


def check_rows(rows, previous=None):
    """Run all checks on one day's rows (or several days, for a backfill).

    Args:
        rows: DataFrame or list of dicts with the staging CSV columns. YouTube columns
            may be absent. Rows with source == "backfill" skip the rank-gap and YouTube checks.
        previous: optional already-loaded rows (date, spotify_id, artist, track, streams),
            used by the missing-day and spike checks. It should include at least the
            latest loaded date before the incoming ones; without it only gaps and spikes
            inside `rows` are found.
    Returns (clean_rows, issues): a DataFrame with the input columns (numbers as ints,
    blanks as None) and a list of at most one issue dict per check.
    Raises ValueError on a missing or unparsable date, KeyError on a missing required column.
    Limits: backfill only holds songs on today's chart, so its rank gaps are expected
    and not checked. Rows without a spotify_id are kept (dim_track requires one, so the
    loader must handle them). Empty input returns no issues.
    """
    raw = pd.DataFrame(rows)
    if raw.empty:
        return raw, []
    df = _prepare(raw)
    if df["date"].isna().any():
        raise ValueError("row without a date")
    prev = None if previous is None or len(previous) == 0 else _prepare(previous)
    backfill = df["source"].eq("backfill") if "source" in df else pd.Series(False, index=df.index)
    issues = []
    day = pd.Timedelta(days=1).to_pytimedelta()

    # missing day: flag only, never invent rows
    incoming = set(df["date"])
    known = sorted(incoming | (set(prev["date"]) if prev is not None else set()))
    missing = [a + day * i for a, b in zip(known, known[1:]) if b in incoming for i in range(1, (b - a).days)]
    if missing:
        issues.append(_issue("missing_day", len(missing), "warn", "flagged", ", ".join(map(str, missing))))

    # rank gaps are judged on the incoming rows, so our own drops don't create false ones
    gaps, count = [], 0
    for d, group in df[~backfill].groupby("date"):
        absent = sorted(set(range(1, 201)) - set(group["rank"].dropna()))
        if absent:
            count += len(absent)
            gaps.append(f"{d}: ranks {', '.join(map(str, absent))}")
    if gaps:
        issues.append(_issue("rank_gap", count, "warn", "flagged", "; ".join(gaps)))

    # before dedup, so a broken row can't win over its good duplicate
    ok = df["streams"].gt(0) & df["rank"].isin(range(1, 201))
    if not ok.all():
        bad = df[~ok]
        issues.append(_issue("impossible_value", len(bad), "error", "dropped",
                             "; ".join(f"{r.date} {r.artist} - {r.track}" for r in bad.itertuples())))
    df = df[ok]

    extra = df.sort_values("rank", kind="stable").duplicated(["date", "song_key"]).sort_index()
    if extra.any():
        issues.append(_issue("duplicate_track", extra.sum(), "warn", "dropped",
                             "; ".join(f"{r.date} {r.artist} - {r.track}" for r in df[extra].itertuples())))
    df = df[~extra]

    # spike: compare with the same song exactly one day earlier (loaded or in this batch)
    history = pd.concat([prev, df]) if prev is not None else df
    streams = history.drop_duplicates(["date", "song_key"], keep="last").set_index(["date", "song_key"])["streams"].to_dict()
    spikes = [f"{r.date} {r.artist} - {r.track}" for r in df.itertuples()
              if (before := streams.get((r.date - day, r.song_key), 0)) > 0 and r.streams >= 10 * before]
    if spikes:
        issues.append(_issue("stream_spike", len(spikes), "warn", "flagged", "; ".join(spikes)))

    if "video_id" in df or "views" in df:
        daily = df[~backfill.loc[df.index]]
        blank = pd.Series(False, index=daily.index)
        for col in ("video_id", "views"):
            blank |= daily[col].isna() if col in daily else True
        if blank.any():
            issues.append(_issue("missing_youtube", blank.sum(), "info", "kept",
                                 "no video id or no stats", "fact_video_daily"))

    df = df.drop(columns="song_key")
    for col in df.columns.intersection(NUMBERS):
        df[col] = df[col].astype("Int64")
    # plain Python values and None, which psycopg can insert
    return df.astype(object).where(df.notna(), None).reset_index(drop=True), issues
