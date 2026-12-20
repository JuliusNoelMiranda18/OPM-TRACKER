-- v_verified_top: top 10 verified OPM songs on the latest chart date, backfill excluded (Page 2 ranking card).
-- Depends on v_chart_movement. Used by sheets_export (tab) and scripts/build_workbook.py (Page 2 "Verified top"). Safe to re-run.
--
-- Verified = opm_label 'opm' AND opm_verified. Order = PH rank, so the position is 1..10 among verified songs only.
-- vtop_label: "position  track" (two spaces, track cut at 34 characters; the row header).
-- vtop_text: "artist  ·  PH #rank  ·  1.2M" (bar label, artist cut at 22 characters). vtop_streams = the day's streams (bar length).
-- vtop_date (last column: CREATE OR REPLACE only appends columns) = the chart date, the Tableau date key.
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_verified_top WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement WHERE source <> 'backfill'),
top AS (
    SELECT m.*, row_number() OVER (ORDER BY m.rank) AS pos
    FROM v_chart_movement m, latest
    WHERE m.date = latest.d AND m.source <> 'backfill' AND m.opm_label = 'opm' AND COALESCE(m.opm_verified, false)
)
SELECT pos || '  ' || CASE WHEN length(track) > 34 THEN left(track, 33) || '…' ELSE track END AS vtop_label,
       streams::bigint AS vtop_streams,
       CASE WHEN length(artist) > 22 THEN left(artist, 21) || '…' ELSE artist END
           || '  ·  PH #' || rank || '  ·  ' || round(streams / 1000000.0, 1) || 'M' AS vtop_text,
       date AS vtop_date
FROM top
WHERE pos <= 10
ORDER BY pos;

REVOKE ALL ON v_verified_top FROM PUBLIC, anon, authenticated;
