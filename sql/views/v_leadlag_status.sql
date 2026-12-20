-- v_leadlag_status: one row saying how much history exists for the lead-lag check (src/leadlag.py).
-- Depends on fact_video_daily, fact_chart_daily, dim_date. Used by sheets_export (tab) and the Page 3 lead-lag card. Safe to re-run.
--
-- The correlation itself is computed in pandas (src/leadlag.py) and is NOT reproduced in SQL.
-- leadlag_dates approximates leadlag's lag-0 'days': dates with video stats on d, d-1, d-2 and chart rows on d, d-1
--   (view change needs 3 video days, stream change needs 2 chart days). leadlag also needs 30+ pairs per lag.
-- leadlag_asof: latest non-backfill chart date (same as the other views); the date key that relates this view to v_overview_daily in Tableau.
-- leadlag_needed = MIN_DAYS = 7; leadlag_ready is 1 once leadlag_dates reaches it.
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_leadlag_status WITH (security_invoker = false) AS
WITH v AS (SELECT DISTINCT d.date FROM fact_video_daily f JOIN dim_date d USING (date_key)),
c AS (SELECT DISTINCT d.date FROM fact_chart_daily f JOIN dim_date d USING (date_key)),
n AS (
    SELECT count(*) AS days FROM v
    WHERE EXISTS (SELECT 1 FROM v x WHERE x.date = v.date - 1) AND EXISTS (SELECT 1 FROM v x WHERE x.date = v.date - 2)
      AND EXISTS (SELECT 1 FROM c x WHERE x.date = v.date) AND EXISTS (SELECT 1 FROM c x WHERE x.date = v.date - 1)
)
SELECT days::int AS leadlag_dates,
       7 AS leadlag_needed,
       (days >= 7)::int AS leadlag_ready,
       CASE WHEN days >= 7 THEN 'Enough history to test: run src/leadlag.py'
            ELSE 'Collecting data: ' || days || ' of 7 days needed' END AS leadlag_text,
       (SELECT max(d.date) FROM fact_chart_daily f JOIN dim_date d USING (date_key) WHERE f.source <> 'backfill') AS leadlag_asof  -- last: CREATE OR REPLACE only appends columns
FROM n;

REVOKE ALL ON v_leadlag_status FROM PUBLIC, anon, authenticated;
