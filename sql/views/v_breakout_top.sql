-- v_breakout_top: top 8 flagged breakouts of the latest breakout week, by growth_z (Page 3 list card).
-- Depends on v_breakout_watch. Used by sheets_export (tab) and the Page 3 card. Safe to re-run.
--
-- flag_status: 'Verified' = opm_label 'opm' AND opm_verified, else 'Other'. flag_label: "track  ·  artist".
-- flag_bar = growth_z (rounded, 2 dp). flag_text: "▲ rank_change_7d  ·  #rank  ·  surge|climb". flags_total = all flags that week.
-- With no flags it returns one placeholder row ("No flags yet", 0).
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_breakout_top WITH (security_invoker = false) AS
WITH wk AS (SELECT max(week_start) AS w FROM v_breakout_watch),
top AS (
    SELECT b.*, count(*) OVER () AS n
    FROM v_breakout_watch b, wk
    WHERE b.week_start = wk.w
    ORDER BY b.growth_z DESC NULLS LAST, b.rank
    LIMIT 8
)
SELECT week_start AS flag_week,
       CASE WHEN opm_label = 'opm' AND COALESCE(opm_verified, false) THEN 'Verified' ELSE 'Other' END AS flag_status,
       track || '  ·  ' || artist AS flag_label,
       round(growth_z::numeric, 2)::float8 AS flag_bar,
       '▲ ' || rank_change_7d || '  ·  #' || COALESCE(rank::text, '?')
           || '  ·  ' || CASE reason WHEN 'growth_z' THEN 'streams surge' ELSE 'rank climb' END AS flag_text,
       (SELECT count(*) FROM v_breakout_watch, wk WHERE week_start = wk.w)::int AS flags_total
FROM top
UNION ALL
SELECT NULL, 'Other', 'No flags yet', 0, '', 0
WHERE NOT EXISTS (SELECT 1 FROM top);

REVOKE ALL ON v_breakout_top FROM PUBLIC, anon, authenticated;
