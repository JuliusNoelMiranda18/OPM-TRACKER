-- v_data_health: one row per pipeline run, with its data quality issues.
-- Depends on pipeline_runs, dq_log. Used by Looker. Safe to re-run.
--
-- run_date is the Manila date the run started. issue_count counts dq_log entries, not affected rows.
-- pipeline_runs.error_message and dq_log.detail are left out on purpose: error text is not
--   guaranteed to be masked (db.load stores the raw exception).
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_data_health WITH (security_invoker = false) AS
SELECT r.run_id,
       r.job,
       (r.started_at AT TIME ZONE 'Asia/Manila')::date AS run_date,
       r.started_at,
       r.finished_at,
       r.status,
       r.rows_loaded,
       COUNT(q.id) AS issue_count,
       STRING_AGG(format('%s: %s, %s, rows=%s', q.severity, q.check_name, q.action,
                         COALESCE(q.rows_affected::text, '?')), '; ' ORDER BY q.id)
           FILTER (WHERE q.id IS NOT NULL) AS issue_summary
FROM pipeline_runs r
LEFT JOIN dq_log q USING (run_id)
GROUP BY r.run_id;

REVOKE ALL ON v_data_health FROM PUBLIC, anon, authenticated;
