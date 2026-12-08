-- v_verified_opm: one row per chart date per verified OPM song (opm_label = 'opm' AND opm_verified).
-- Depends on v_chart_movement, v_opm_share. Used by Looker. Safe to re-run.
--
-- opm_rank: order among that day's verified OPM songs by PH rank (1 = highest).
-- verified_opm_share is the whole day's value (same on each row); NULL on backfill-only dates,
--   where opm_rank also covers only the songs that were backfilled.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_verified_opm WITH (security_invoker = false) AS
SELECT m.date,
       RANK() OVER (PARTITION BY m.date ORDER BY m.rank) AS opm_rank,
       m.rank,
       m.track_key,
       m.track,
       m.artist,
       m.streams,
       m.stream_growth_7d,
       s.verified_opm_share
FROM v_chart_movement m
LEFT JOIN v_opm_share s USING (date)
WHERE m.opm_label = 'opm' AND m.opm_verified;

REVOKE ALL ON v_verified_opm FROM PUBLIC, anon, authenticated;
