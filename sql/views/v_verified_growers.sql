-- v_verified_growers: top 5 verified OPM songs by 7-day stream growth on the latest chart date, backfill excluded.
-- Depends on v_chart_movement. Used by sheets_export (tab) for Page 2 "OPM Muna!". Safe to re-run.
--
-- Verified = opm_label = 'opm' AND opm_verified. Only stream_growth_7d > 0.
-- Floor: streams >= 100000 per day, so tiny songs cannot dominate. Chosen from the data on 2026-12-19:
--   the smallest verified chart song has about 144k streams, so 100000 is the round number below it
--   (no current row is cut; it only guards future tiny songs). Raise it if low-stream songs start topping the list.
-- grow_label: "track  ·  artist". grow_pct: growth as a percent (34.5 = +34.5%). grow_text: "+34%  ·  now #12".
-- With no grower it returns one placeholder row ("No verified growers this week", 0).
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_verified_growers WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement WHERE source <> 'backfill'),
top AS (
    SELECT m.*
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill'
      AND m.opm_label = 'opm' AND COALESCE(m.opm_verified, false)
      AND m.stream_growth_7d > 0 AND m.streams >= 100000
    ORDER BY m.stream_growth_7d DESC, m.rank
    LIMIT 5
)
SELECT date AS chart_date,
       'Verified OPM' AS grow_status,
       track || '  ·  ' || artist AS grow_label,
       round((stream_growth_7d * 100)::numeric, 1)::double precision AS grow_pct,
       '+' || round(stream_growth_7d * 100) || '%  ·  now #' || rank AS grow_text
FROM top
UNION ALL
SELECT d, 'Verified OPM', 'No verified growers this week', 0, ''
FROM latest WHERE NOT EXISTS (SELECT 1 FROM top);

REVOKE ALL ON v_verified_growers FROM PUBLIC, anon, authenticated;
