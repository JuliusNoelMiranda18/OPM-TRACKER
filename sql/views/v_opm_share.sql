-- v_opm_share: one row per chart date, with the verified OPM share of that day's chart streams.
-- Depends on sql/schema.sql. Used by Looker. Safe to re-run.
--
-- verified OPM: opm_label = 'opm' AND opm_verified. The share is a minimum: unverified and unknown
--   songs count in the total but never as OPM.
-- Backfill rows are excluded: they are not a full market day.
-- verified_opm_share is 0-1; NULL only if the day has no stream total to divide by.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_opm_share WITH (security_invoker = false) AS
WITH daily AS (
    SELECT d.date,
           COUNT(*) AS songs,
           COUNT(*) FILTER (WHERE t.opm_label = 'opm' AND t.opm_verified) AS verified_opm_songs,
           SUM(f.streams)::bigint AS total_streams,
           COALESCE(SUM(f.streams) FILTER (WHERE t.opm_label = 'opm' AND t.opm_verified), 0)::bigint
               AS verified_opm_streams
    FROM fact_chart_daily f
    JOIN dim_date d USING (date_key)
    JOIN dim_track t USING (track_key)
    WHERE f.source <> 'backfill'
    GROUP BY d.date
)
SELECT *,
       verified_opm_streams::double precision / NULLIF(total_streams, 0) AS verified_opm_share
FROM daily;

REVOKE ALL ON v_opm_share FROM PUBLIC, anon, authenticated;
