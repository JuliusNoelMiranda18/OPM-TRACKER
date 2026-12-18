-- v_climbers: top 5 climbers (rank_change_7d > 0) on the latest chart date, backfill rows excluded.
-- Depends on v_chart_movement. Used by sheets_export (tab) and scripts/build_workbook.py (Page 1 Climbers panel). Safe to re-run.
--
-- mover_status: 'Verified' = opm_label 'opm' AND opm_verified, else 'Other'. mover_label: "track  ·  artist".
-- mover_text: "▲ n  ·  now #rank". With no climber it returns one placeholder row ("No climbers this week", 0).
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_climbers WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement),
top AS (
    SELECT m.*
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill' AND m.rank_change_7d > 0
    ORDER BY m.rank_change_7d DESC, m.rank
    LIMIT 5
)
SELECT date AS chart_date,
       CASE WHEN opm_label = 'opm' AND COALESCE(opm_verified, false) THEN 'Verified' ELSE 'Other' END AS mover_status,
       track || '  ·  ' || artist AS mover_label,
       rank_change_7d::int AS mover_change,
       '▲ ' || rank_change_7d || '  ·  now #' || rank AS mover_text
FROM top
UNION ALL
SELECT d, 'Other', 'No climbers this week', 0, ''
FROM latest WHERE NOT EXISTS (SELECT 1 FROM top);

REVOKE ALL ON v_climbers FROM PUBLIC, anon, authenticated;
