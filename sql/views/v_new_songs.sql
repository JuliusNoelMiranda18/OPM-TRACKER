-- v_new_songs: top 5 new songs (days_on_chart <= 7, no rank 7 days ago) by rank on the latest chart date, backfill excluded.
-- Depends on v_chart_movement. Used by sheets_export (tab) and scripts/build_workbook.py (Page 1 New songs panel). Safe to re-run.
--
-- new_status: 'Verified' = opm_label 'opm' AND opm_verified, else 'Other'. new_label: "#rank  track".
-- new_text: "artist  ·  0.17M" (streams in millions, 2 decimals). With no new song it returns one placeholder row ("No new songs this week", 0).
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_new_songs WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement),
top AS (
    SELECT m.*
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill' AND m.days_on_chart <= 7 AND m.rank_change_7d IS NULL
    ORDER BY m.rank
    LIMIT 5
)
SELECT date AS chart_date,
       CASE WHEN opm_label = 'opm' AND COALESCE(opm_verified, false) THEN 'Verified' ELSE 'Other' END AS new_status,
       '#' || rank || '  ' || track AS new_label,
       streams::bigint AS new_streams,
       artist || '  ·  ' || to_char(streams / 1e6, 'FM990.00') || 'M' AS new_text
FROM top
UNION ALL
SELECT d, 'Other', 'No new songs this week', 0, ''
FROM latest WHERE NOT EXISTS (SELECT 1 FROM top);

REVOKE ALL ON v_new_songs FROM PUBLIC, anon, authenticated;
