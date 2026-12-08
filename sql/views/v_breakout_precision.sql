-- v_breakout_precision: one row per breakout week, with the share of flagged songs still charting 14 days later.
-- Depends on sql/schema.sql (breakouts, fact_chart_daily, dim_date). Used by Looker. Safe to re-run.
--
-- check_date = judged_date + 14. still_charting counts flagged tracks with a chart row on exactly that date
--   (any source). precision is 0-1.
-- A week appears only once a non-backfill chart row is stored for check_date: backfilled dates are partial
--   and would show flagged songs as dropped off. So unreached or missed dates are not counted as failures.
--   Rows with NULL judged_date are excluded.
-- Runs with the owner's rights (security_invoker = false): the tables have RLS with no policies.
-- The REVOKE at the end keeps the Supabase API (anon, authenticated) from reading it.
CREATE OR REPLACE VIEW v_breakout_precision WITH (security_invoker = false) AS
WITH flags AS (
    SELECT week_start, judged_date, judged_date + 14 AS check_date, track_key
    FROM breakouts
    WHERE judged_date IS NOT NULL
)
SELECT b.week_start,
       b.judged_date,
       b.check_date,
       COUNT(*) AS flagged,
       COUNT(f.track_key) AS still_charting,
       COUNT(f.track_key)::double precision / COUNT(*) AS precision
FROM flags b
JOIN dim_date d ON d.date = b.check_date
LEFT JOIN fact_chart_daily f ON f.date_key = d.date_key AND f.track_key = b.track_key
WHERE EXISTS (SELECT 1 FROM fact_chart_daily x WHERE x.date_key = d.date_key AND x.source <> 'backfill')
GROUP BY b.week_start, b.judged_date, b.check_date;

REVOKE ALL ON v_breakout_precision FROM PUBLIC, anon, authenticated;
