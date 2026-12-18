-- v_opm_depth: verified OPM presence per chart-position bucket on the latest chart date, backfill excluded.
-- Depends on v_chart_movement. Used by sheets_export (tab) for Page 2 "OPM Muna!". Safe to re-run.
--
-- Verified = opm_label = 'opm' AND opm_verified (same flag as v_opm_share). Buckets: Top 10, Top 11-50, Top 51-200.
-- verified_share is 0-1 (verified_streams / streams); depth_text is "verified of songs", e.g. '6 of 10'.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_opm_depth WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement WHERE source <> 'backfill'),
b AS (
    SELECT m.date, m.streams,
           (m.opm_label = 'opm' AND COALESCE(m.opm_verified, false)) AS v,
           CASE WHEN m.rank <= 10 THEN 1 WHEN m.rank <= 50 THEN 2 ELSE 3 END AS bucket_order
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill'
)
SELECT date AS chart_date,
       (ARRAY['Top 10', 'Top 11-50', 'Top 51-200'])[bucket_order] AS bucket,
       bucket_order,
       COUNT(*)::int AS songs,
       (COUNT(*) FILTER (WHERE v))::int AS verified_songs,
       SUM(streams)::bigint AS streams,
       COALESCE(SUM(streams) FILTER (WHERE v), 0)::bigint AS verified_streams,
       COALESCE(SUM(streams) FILTER (WHERE v), 0)::double precision / NULLIF(SUM(streams), 0) AS verified_share,
       (COUNT(*) FILTER (WHERE v)) || ' of ' || COUNT(*) AS depth_text
FROM b
GROUP BY date, bucket_order;

REVOKE ALL ON v_opm_depth FROM PUBLIC, anon, authenticated;
