-- v_health_summary: six plain-language pipeline health checks, one row each (Page 5 status list).
-- Depends on pipeline_runs, dq_log, fact_chart_daily, fact_video_daily, dim_date. Used by sheets_export (tab) and the Page 5 card. Safe to re-run.
--
-- health_status is 'ok' or 'warn'. Dates are Manila. Freshness = days from the latest non-backfill chart date to today (warn above 3).
-- Quality counts only warn/error entries from dq_log in the last 14 days; detail and error text are never exposed.
-- health_asof (last column: CREATE OR REPLACE cannot insert mid-list) = latest non-backfill chart date, the Tableau date key.
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_health_summary WITH (security_invoker = false) AS
WITH today AS (SELECT (now() AT TIME ZONE 'Asia/Manila')::date AS d),
last_run AS (SELECT * FROM pipeline_runs WHERE job = 'daily' ORDER BY run_id DESC LIMIT 1),
chart AS (
    SELECT max(d.date) AS latest FROM fact_chart_daily f JOIN dim_date d USING (date_key) WHERE f.source <> 'backfill'
),
recent AS (
    SELECT count(*) AS runs, count(*) FILTER (WHERE status = 'success') AS ok_runs
    FROM pipeline_runs WHERE job = 'daily' AND started_at >= now() - interval '14 days'
),
issues AS (
    SELECT count(*) AS n FROM dq_log q JOIN pipeline_runs r USING (run_id)
    WHERE q.severity IN ('warn', 'error') AND r.started_at >= now() - interval '14 days'
),
yt AS (
    SELECT (SELECT count(*) FROM fact_video_daily WHERE date_key = (SELECT max(date_key) FROM fact_video_daily)) AS vids
)
SELECT u.*, (SELECT latest FROM chart) AS health_asof FROM (
SELECT 1 AS health_order, 'Latest daily run' AS health_check,
       status || ' on ' || to_char(started_at AT TIME ZONE 'Asia/Manila', 'Mon DD') AS health_text,
       CASE WHEN status = 'success' THEN 'ok' ELSE 'warn' END AS health_status
FROM last_run
UNION ALL
SELECT 2, 'Chart freshness',
       'Latest chart ' || to_char(latest, 'Mon DD') || ', ' || (today.d - latest) || ' days old',
       CASE WHEN today.d - latest <= 3 THEN 'ok' ELSE 'warn' END
FROM chart, today
UNION ALL
SELECT 3, 'Runs, last 14 days', ok_runs || ' of ' || runs || ' succeeded',
       CASE WHEN ok_runs = runs THEN 'ok' ELSE 'warn' END
FROM recent
UNION ALL
SELECT 4, 'Songs loaded, last run', COALESCE(rows_loaded::text, '0') || ' of 200 chart rows',
       CASE WHEN COALESCE(rows_loaded, 0) >= 190 THEN 'ok' ELSE 'warn' END
FROM last_run
UNION ALL
SELECT 5, 'YouTube coverage', vids || ' of 200 songs have video stats',
       CASE WHEN vids >= 180 THEN 'ok' ELSE 'warn' END
FROM yt
UNION ALL
SELECT 6, 'Data quality, last 14 days', n || CASE WHEN n = 1 THEN ' warning' ELSE ' warnings' END,
       CASE WHEN n = 0 THEN 'ok' ELSE 'warn' END
FROM issues
) u;

REVOKE ALL ON v_health_summary FROM PUBLIC, anon, authenticated;
