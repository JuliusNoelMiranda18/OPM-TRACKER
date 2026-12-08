-- v_chart_movement: one row per track per chart date, with movement against earlier days.
-- Depends on sql/schema.sql. Used by Looker, breakout, recap and evaluate. Safe to re-run.
--
-- rank_change_1d / rank_change_7d: earlier rank minus this rank (positive = climbed).
-- stream_growth_7d: streams / streams exactly 7 days earlier - 1 (0.25 = +25%). Same weekday on both
--   sides, so the weekly listening cycle cancels out; one value per day, so it can be averaged over 28 days.
-- Each comparison is NULL when that exact calendar date is not stored for the track (new entry,
--   dropped off the chart, or a missed run). days_on_chart is as stored: NULL on backfill rows.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_chart_movement WITH (security_invoker = false) AS
WITH chart AS (
    SELECT d.date, f.track_key, f.rank, f.streams, f.days_on_chart, f.source
    FROM fact_chart_daily f
    JOIN dim_date d USING (date_key)
),
previous AS (
    SELECT *,
           LAG(date) OVER w AS prev_date,
           LAG(rank) OVER w AS prev_rank
    FROM chart
    WINDOW w AS (PARTITION BY track_key ORDER BY date)
)
SELECT c.date,
       c.track_key,
       t.track_name AS track,
       a.artist_name AS artist,
       c.rank,
       c.streams,
       c.days_on_chart,
       c.source,
       t.opm_label,
       t.opm_verified,
       CASE WHEN c.prev_date = c.date - 1 THEN c.prev_rank - c.rank END AS rank_change_1d,
       w.rank - c.rank AS rank_change_7d,
       c.streams::double precision / NULLIF(w.streams, 0) - 1 AS stream_growth_7d
FROM previous c
JOIN dim_track t USING (track_key)
JOIN dim_artist a USING (artist_key)
-- a join, not LAG(…, 7): LAG counts rows, so any gap would shift it to the wrong date
LEFT JOIN chart w ON w.track_key = c.track_key AND w.date = c.date - 7;

REVOKE ALL ON v_chart_movement FROM PUBLIC, anon, authenticated;
