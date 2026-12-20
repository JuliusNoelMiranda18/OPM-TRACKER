-- v_artist_tracks: one row per artist, track and chart date (artist drill-down).
-- Depends on v_chart_movement. Used by Looker. Safe to re-run.
--
-- artist is the credited artist as stored for the track.
-- track_now_rank (appended column): the track's rank on the latest non-backfill chart date, NULL when it is not on that chart; same on every row of the track.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_artist_tracks WITH (security_invoker = false) AS
SELECT artist,
       track,
       track_key,
       date,
       rank,
       streams,
       opm_label,
       opm_verified,
       source,
       max(CASE WHEN date = (SELECT max(date) FROM v_chart_movement WHERE source <> 'backfill') THEN rank END)
           OVER (PARTITION BY track_key) AS track_now_rank
FROM v_chart_movement;

REVOKE ALL ON v_artist_tracks FROM PUBLIC, anon, authenticated;
