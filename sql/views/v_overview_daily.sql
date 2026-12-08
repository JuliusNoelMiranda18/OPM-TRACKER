-- v_overview_daily: one row per chart date per song (main PH trending view).
-- Depends on v_chart_movement, fact_chart_daily, fact_video_daily, dim_date. Used by Looker. Safe to re-run.
--
-- youtube_views: the track's latest cumulative total, counted on views_as_of. It is the same on every
--   chart date and usually newer than the chart, so it is not "views on that date". NULL if never collected.
-- latest_chart_date: newest stored chart date, so the page can show both as-of dates.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_overview_daily WITH (security_invoker = false) AS
WITH latest_views AS (
    SELECT DISTINCT ON (f.track_key) f.track_key, f.views, d.date
    FROM fact_video_daily f
    JOIN dim_date d USING (date_key)
    WHERE f.views IS NOT NULL
    ORDER BY f.track_key, d.date DESC
)
SELECT m.date,
       m.rank,
       m.track_key,
       m.track,
       m.artist,
       m.streams,
       m.rank_change_1d,
       m.rank_change_7d,
       m.stream_growth_7d,
       m.opm_label,
       m.opm_verified,
       m.source,
       m.days_on_chart,
       v.views AS youtube_views,
       v.date AS views_as_of,
       (SELECT max(d.date) FROM fact_chart_daily f JOIN dim_date d USING (date_key)) AS latest_chart_date
FROM v_chart_movement m
LEFT JOIN latest_views v USING (track_key);

REVOKE ALL ON v_overview_daily FROM PUBLIC, anon, authenticated;
