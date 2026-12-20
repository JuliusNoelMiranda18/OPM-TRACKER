-- v_breakout_top: two flag lists of the latest breakout week (Page 2 "Breakouts"): top 8 verified OPM and top 6 of all flags.
-- Depends on v_breakout_watch. Used by sheets_export (tab) and the Breakouts page cards. Safe to re-run.
--
-- flag_list: 'Verified' (verified OPM flags only, up to 8) or 'All' (every flag, up to 6); a song can sit in both.
-- flag_status: 'Verified' = opm_label 'opm' AND opm_verified, else 'Other'. flag_label: "track  ·  artist".
-- flag_bar = growth score (growth_z, 2 dp) floored at 0, NULL score = 0 (bar length only). Lists are ordered by growth_z, NULLs last.
-- flag_text: "score 3.2  ·  PH #80  ·  ▲ 4  ·  streams surge|rank climb" ("score n/a" when the song has too little history for a z score).
-- Both flag types store the same growth_z (see src/breakout.py), so the score is comparable across them.
-- flags_total = all flags that week, flags_verified = verified OPM flags that week (appended columns).
-- A list with no rows returns one placeholder row ("No verified OPM flags this week" / "No flags yet") with bar 0.
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_breakout_top WITH (security_invoker = false) AS
WITH wk AS (SELECT max(week_start) AS w FROM v_breakout_watch),
f AS (
    SELECT b.*, (b.opm_label = 'opm' AND COALESCE(b.opm_verified, false)) AS v
    FROM v_breakout_watch b, wk
    WHERE b.week_start = wk.w
),
lists AS (
    SELECT f.*, 'Verified' AS lst,
           row_number() OVER (ORDER BY growth_z DESC NULLS LAST, rank) AS n
    FROM f WHERE v
    UNION ALL
    SELECT f.*, 'All' AS lst,
           row_number() OVER (ORDER BY growth_z DESC NULLS LAST, rank) AS n
    FROM f
),
top AS (SELECT * FROM lists WHERE (lst = 'Verified' AND n <= 8) OR (lst = 'All' AND n <= 6)),
tot AS (SELECT count(*)::int AS total, (count(*) FILTER (WHERE v))::int AS verified FROM f)
SELECT week_start AS flag_week,
       CASE WHEN v THEN 'Verified' ELSE 'Other' END AS flag_status,
       track || '  ·  ' || artist AS flag_label,
       round(GREATEST(COALESCE(growth_z, 0), 0)::numeric, 2)::float8 AS flag_bar,
       'score ' || COALESCE(round(growth_z::numeric, 1)::text, 'n/a')
           || '  ·  PH #' || COALESCE(rank::text, '?')
           || '  ·  ' || CASE WHEN rank_change_7d > 0 THEN '▲ ' || rank_change_7d
                             WHEN rank_change_7d < 0 THEN '▼ ' || abs(rank_change_7d) ELSE '–' END
           || '  ·  ' || CASE reason WHEN 'growth_z' THEN 'streams surge' ELSE 'rank climb' END AS flag_text,
       (SELECT total FROM tot) AS flags_total,
       lst AS flag_list,
       (SELECT verified FROM tot) AS flags_verified
FROM top
UNION ALL
SELECT wk.w, 'Other', 'No verified OPM flags this week', 0, '', tot.total, 'Verified', tot.verified
FROM wk, tot WHERE NOT EXISTS (SELECT 1 FROM top WHERE lst = 'Verified')
UNION ALL
SELECT wk.w, 'Other', 'No flags yet', 0, '', tot.total, 'All', tot.verified
FROM wk, tot WHERE NOT EXISTS (SELECT 1 FROM top WHERE lst = 'All');

REVOKE ALL ON v_breakout_top FROM PUBLIC, anon, authenticated;
