"""Supabase Postgres access: validated, repeatable loads and the lookups the daily run needs.

Depends on: psycopg, src.config (SUPABASE_DB_URL, never printed), src.checks; tables in sql/schema.sql.
Used by: scripts/load_history; daily.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from src import checks, config

ARTIST_SQL = """
INSERT INTO dim_artist AS t (artist_name, is_opm, opm_source, musicbrainz_id) VALUES (%s, %s, %s, %s)
ON CONFLICT (artist_name) DO UPDATE SET
    is_opm         = CASE WHEN excluded.opm_source = 'unknown' THEN t.is_opm ELSE excluded.is_opm END,
    opm_source     = CASE WHEN excluded.opm_source = 'unknown' THEN t.opm_source ELSE excluded.opm_source END,
    musicbrainz_id = COALESCE(excluded.musicbrainz_id, t.musicbrainz_id)
"""
# label, reason and verified move together, and only when the incoming label is known
# ('unknown' with reason 'override' is an owner override, so it does replace the stored label)
TRACK_SQL = """
INSERT INTO dim_track AS t (spotify_id, track_name, artist_key, youtube_video_id, first_seen,
                            language, opm_label, opm_reason, opm_verified)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (spotify_id) DO UPDATE SET
    track_name       = excluded.track_name,
    artist_key       = excluded.artist_key,
    youtube_video_id = COALESCE(excluded.youtube_video_id, t.youtube_video_id),
    first_seen       = LEAST(t.first_seen, excluded.first_seen),
    language         = COALESCE(NULLIF(excluded.language, 'unsure'), t.language, excluded.language),
    opm_label        = CASE WHEN excluded.opm_label = 'unknown' AND excluded.opm_reason IS DISTINCT FROM 'override' THEN t.opm_label ELSE excluded.opm_label END,
    opm_reason       = CASE WHEN excluded.opm_label = 'unknown' AND excluded.opm_reason IS DISTINCT FROM 'override' THEN t.opm_reason ELSE excluded.opm_reason END,
    opm_verified     = CASE WHEN excluded.opm_label = 'unknown' AND excluded.opm_reason IS DISTINCT FROM 'override' THEN COALESCE(t.opm_verified, excluded.opm_verified)
                            ELSE excluded.opm_verified END
"""
DATE_SQL = """
INSERT INTO dim_date (date_key, date, day_of_week, week_start, month, year, is_weekend)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (date_key) DO UPDATE SET date = excluded.date, day_of_week = excluded.day_of_week,
    week_start = excluded.week_start, month = excluded.month, year = excluded.year,
    is_weekend = excluded.is_weekend
"""
CHART_SQL = """
INSERT INTO fact_chart_daily AS t (date_key, track_key, rank, streams, days_on_chart, source)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (date_key, track_key) DO UPDATE SET rank = excluded.rank, streams = excluded.streams,
    days_on_chart = COALESCE(excluded.days_on_chart, t.days_on_chart), source = excluded.source
WHERE NOT (t.source = 'daily' AND excluded.source = 'backfill')
"""
VIDEO_SQL = """
INSERT INTO fact_video_daily AS t (date_key, track_key, views, likes, comments) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (date_key, track_key) DO UPDATE SET views = COALESCE(excluded.views, t.views),
    likes = COALESCE(excluded.likes, t.likes), comments = COALESCE(excluded.comments, t.comments)
"""


def connect():
    """Open an autocommit connection to SUPABASE_DB_URL (use `with`; close when done).

    Prepared statements are off because Supabase's transaction pooler does not support them.
    Raises RuntimeError if the URL is not set, psycopg.OperationalError if it cannot connect.
    """
    if not config.SUPABASE_DB_URL:
        raise RuntimeError("SUPABASE_DB_URL is not set")
    return psycopg.connect(config.SUPABASE_DB_URL, autocommit=True, prepare_threshold=None, connect_timeout=15)


def video_ids(conn):
    """Return {spotify_id: youtube_video_id} for every stored track that has one."""
    return dict(conn.execute(
        "SELECT spotify_id, youtube_video_id FROM dim_track WHERE youtube_video_id IS NOT NULL").fetchall())


def opm_labels(conn):
    """Return {spotify_id: {label, verified, reason, language}} for tracks with a known (not 'unknown') label."""
    rows = conn.execute("SELECT spotify_id, opm_label, opm_verified, opm_reason, language "
                        "FROM dim_track WHERE opm_label <> 'unknown'").fetchall()
    return {r[0]: dict(zip(("label", "verified", "reason", "language"), r[1:])) for r in rows}


def previous_rows(conn, first, last):
    """Loaded chart rows for check_rows: from the latest date before `first` up to `last`.

    Args: conn; first and last, the incoming date range. Returns a list of dicts
    {date, spotify_id, artist, track, streams}.
    """
    cur = conn.execute("""
        SELECT d.date, t.spotify_id, a.artist_name, t.track_name, f.streams
        FROM fact_chart_daily f
        JOIN dim_date d USING (date_key) JOIN dim_track t USING (track_key) JOIN dim_artist a USING (artist_key)
        WHERE d.date <= %(last)s AND d.date >= COALESCE(
            (SELECT max(d2.date) FROM fact_chart_daily f2 JOIN dim_date d2 USING (date_key)
             WHERE d2.date < %(first)s), %(first)s)""", {"first": first, "last": last})
    return [dict(zip(("date", "spotify_id", "artist", "track", "streams"), r)) for r in cur.fetchall()]


def _date_row(d):
    """Return the dim_date values for a date: ISO day of week (1 = Monday), weeks start Monday."""
    dow = d.isoweekday()
    return (_key(d), d, dow, d - timedelta(days=dow - 1), d.month, d.year, dow >= 6)


def _key(d):
    """Return a date as the YYYYMMDD int used for date_key."""
    return d.year * 10000 + d.month * 100 + d.day


def _collected_date(r):
    """Return the Asia/Manila date a row's YouTube totals were collected.

    Args: r, a row whose collected_at is an ISO string with a UTC offset. Returns a date.
    Raises ValueError if collected_at is missing or unparsable: falling back to the chart
    date would file the totals under the wrong day.
    """
    if not r.get("collected_at"):
        raise ValueError(f"YouTube stats without collected_at: {r['date']} {r['artist']} - {r['track']}")
    return datetime.fromisoformat(r["collected_at"]).astimezone(ZoneInfo("Asia/Manila")).date()


def _write(conn, rows, artists):
    """Upsert checked rows into the dimension and fact tables (caller owns the transaction).

    Args: conn; rows, clean dicts that all have a spotify_id; artists, {name: (is_opm,
    opm_source, musicbrainz_id)}, missing names count as unknown. Returns nothing.
    Accepts opm_verified as a bool or the CSV text 'True'/'False'. Blank label means 'unknown'.
    Chart rows are filed under the chart date, YouTube stats under the Manila date of
    collected_at, so a rerun that day updates them. Stats carried over by daily.save_csv keep
    their older collected_at and so update that older day. Raises ValueError, see _collected_date.
    """
    cur = conn.cursor()
    stats = [(_collected_date(r), r) for r in rows
             if any(r.get(c) is not None for c in ("views", "likes", "comments"))]
    cur.executemany(DATE_SQL, [_date_row(d) for d in sorted({r["date"] for r in rows} | {d for d, _ in stats})])
    names = sorted({r["artist"] for r in rows})
    cur.executemany(ARTIST_SQL, [(n, *artists.get(n, (None, "unknown", None))) for n in names])
    akeys = dict(cur.execute("SELECT artist_name, artist_key FROM dim_artist").fetchall())
    verified = {"True": True, "False": False}
    # oldest first, so the newest name and label of a song win
    cur.executemany(TRACK_SQL, [
        (r["spotify_id"], r["track"], akeys[r["artist"]], r.get("video_id"), r["date"], r.get("language"),
         r.get("is_opm") or "unknown", r.get("opm_reason"),
         None if r.get("opm_verified") is None else verified[str(r["opm_verified"])])
        for r in sorted(rows, key=lambda r: r["date"])])
    tkeys = dict(cur.execute("SELECT spotify_id, track_key FROM dim_track").fetchall())
    cur.executemany(CHART_SQL, [
        (_key(r["date"]), tkeys[r["spotify_id"]], r["rank"], r["streams"], r.get("days_on_chart"), r["source"])
        for r in rows])
    videos = [(_key(d), tkeys[r["spotify_id"]], r.get("views"), r.get("likes"), r.get("comments"))
              for d, r in stats]
    if videos:
        cur.executemany(VIDEO_SQL, videos)


def record_failure(conn, message):
    """Record a daily run that failed before load() as a 'failed' pipeline_runs row.

    Args: conn; message, text that must already be free of secrets. Returns nothing.
    Always inserts a new row (an event log, like load). Raises psycopg.Error.
    """
    conn.execute("INSERT INTO pipeline_runs (job, status, finished_at, error_message) "
                 "VALUES ('daily', 'failed', now(), %s)", (message[:1000],))


def load(conn, rows, source, artists):
    """Check and load chart rows as one run: one transaction, safe to repeat.

    Args: conn, from connect(); rows, dicts with the staging CSV columns (YouTube and OPM
    ones optional), dates as date or ISO text; source, 'daily' or 'backfill'; artists, see _write.
    Returns (run_id, rows_loaded, issues). rows_loaded counts chart rows sent to the upsert,
    including backfill rows ignored because a 'daily' row is already stored.
    Rows without a spotify_id are skipped and logged. dq_log gets new rows on every run.
    Any error rolls back the data and dq_log, marks the run 'failed' and is re-raised.
    """
    run_id = conn.execute("INSERT INTO pipeline_runs (job) VALUES ('daily') RETURNING run_id").fetchone()[0]
    try:
        with conn.transaction():
            rows = [{**r, "source": source} for r in rows]
            dates = [str(r["date"]) for r in rows]
            previous = previous_rows(conn, min(dates), max(dates)) if rows else None
            clean, issues = checks.check_rows(rows, previous)
            clean = clean.to_dict("records")
            keep = [r for r in clean if r["spotify_id"]]
            if len(keep) < len(clean):
                issues.append({"check_name": "missing_spotify_id", "table_name": "dim_track",
                               "rows_affected": len(clean) - len(keep), "severity": "warn", "action": "dropped",
                               "detail": "; ".join(f"{r['date']} {r['artist']} - {r['track']}"
                                                   for r in clean if not r["spotify_id"])})
            if keep:
                _write(conn, keep, artists)
            if issues:
                conn.cursor().executemany(
                    "INSERT INTO dq_log (run_id, check_name, table_name, rows_affected, severity, action, detail) "
                    "VALUES (%(run_id)s, %(check_name)s, %(table_name)s, %(rows_affected)s, %(severity)s, "
                    "%(action)s, %(detail)s)", [{**i, "run_id": run_id} for i in issues])
            conn.execute("UPDATE pipeline_runs SET status = 'success', finished_at = now(), rows_loaded = %s "
                         "WHERE run_id = %s", (len(keep), run_id))
    except Exception as e:
        conn.execute("UPDATE pipeline_runs SET status = 'failed', finished_at = now(), error_message = %s "
                     "WHERE run_id = %s", (f"{type(e).__name__}: {e}"[:1000], run_id))
        raise
    return run_id, len(keep), issues
