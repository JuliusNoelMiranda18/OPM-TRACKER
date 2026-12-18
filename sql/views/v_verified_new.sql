-- v_verified_new: top 5 new verified OPM songs (days_on_chart <= 7, no rank 7 days ago) by rank on the latest chart date, backfill excluded.
-- Depends on v_chart_movement. Used by sheets_export (tab) for Page 2 "OPM Muna!". Safe to re-run.
--
-- Verified = opm_label = 'opm' AND opm_verified. vnew_label: "#rank  track". vnew_text: "artist  ·  0.17M".
-- With no new verified song it returns one placeholder row ("No new verified songs this week", 0).
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_verified_new WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement WHERE source <> 'backfill'),
top AS (
    SELECT m.*
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill'
      AND m.opm_label = 'opm' AND COALESCE(m.opm_verified, false)
      AND m.days_on_chart <= 7 AND m.rank_change_7d IS NULL
    ORDER BY m.rank
    LIMIT 5
)
SELECT date AS chart_date,
       'Verified OPM' AS vnew_status,
       '#' || rank || '  ' || track AS vnew_label,
       streams::bigint AS vnew_streams,
       artist || '  ·  ' || to_char(streams / 1e6, 'FM990.00') || 'M' AS vnew_text
FROM top
UNION ALL
SELECT d, 'Verified OPM', 'No new verified songs this week', 0, ''
FROM latest WHERE NOT EXISTS (SELECT 1 FROM top);

REVOKE ALL ON v_verified_new FROM PUBLIC, anon, authenticated;
