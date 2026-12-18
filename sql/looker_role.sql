-- Read-only login for Looker Studio. Depends on sql/views/*.sql (apply them first). Safe to re-run.
-- Run by the owner in the Supabase SQL editor. No password here: set it there afterwards with
--   ALTER ROLE looker_reader PASSWORD '...';
-- Grants SELECT on the project views only, nothing on tables.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'looker_reader') THEN
        CREATE ROLE looker_reader LOGIN;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO looker_reader;
GRANT SELECT ON
    v_chart_movement,
    v_opm_share,
    v_breakout_precision,
    v_overview_daily,
    v_verified_opm,
    v_breakout_watch,
    v_artist_tracks,
    v_data_health,
    v_climbers,
    v_new_songs
TO looker_reader;
