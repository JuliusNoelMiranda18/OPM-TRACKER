-- v_breakout_watch: one row per flagged breakout (week_start, track).
-- Depends on v_chart_movement, breakouts, dim_track, dim_artist. Used by Looker. Safe to re-run.
--
-- rank and streams are those on judged_date (NULL if judged_date is NULL). rank_change_7d and the
--   YouTube columns are as stored when the song was flagged.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_breakout_watch WITH (security_invoker = false) AS
SELECT b.week_start,
       b.judged_date,
       b.track_key,
       t.track_name AS track,
       a.artist_name AS artist,
       t.opm_label,
       t.opm_verified,
       m.rank,
       m.streams,
       b.reason,
       b.growth_z,
       b.rank_change_7d,
       b.yt_views_change_7d,
       b.yt_check_applied
FROM breakouts b
JOIN dim_track t USING (track_key)
JOIN dim_artist a USING (artist_key)
LEFT JOIN v_chart_movement m ON m.track_key = b.track_key AND m.date = b.judged_date;

REVOKE ALL ON v_breakout_watch FROM PUBLIC, anon, authenticated;
