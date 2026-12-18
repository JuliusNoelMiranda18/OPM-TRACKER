-- v_top_artists: top 10 artists by streams on the latest chart date, backfill excluded (Page 4 list and default pick).
-- Depends on v_chart_movement. Used by sheets_export (tab) and the Page 4 card. Safe to re-run.
--
-- artist is the credited string, so collaborations ("A, B") are their own artist.
-- artist_status: 'Verified' if at least half of the artist's streams come from verified OPM songs, else 'Other'.
-- artist_text: "n songs  ·  top: track". artist_bar = total streams.
-- Runs with the owner's rights (security_invoker = false). REVOKE keeps the Supabase API from reading it.
CREATE OR REPLACE VIEW v_top_artists WITH (security_invoker = false) AS
WITH latest AS (SELECT max(date) AS d FROM v_chart_movement WHERE source <> 'backfill'),
day AS (
    SELECT m.* FROM v_chart_movement m, latest WHERE m.date = latest.d AND m.source <> 'backfill'
),
agg AS (
    SELECT artist,
           count(*) AS songs,
           sum(streams) AS total,
           round(100.0 * sum(streams) FILTER (WHERE opm_label = 'opm' AND COALESCE(opm_verified, false))
                 / NULLIF(sum(streams), 0))::int AS verified_pct,
           (array_agg(track ORDER BY streams DESC))[1] AS top_track
    FROM day GROUP BY artist
)
SELECT (SELECT d FROM latest) AS artist_date,
       artist AS artist_name,
       CASE WHEN COALESCE(verified_pct, 0) >= 50 THEN 'Verified' ELSE 'Other' END AS artist_status,
       total::bigint AS artist_streams,
       songs::int AS artist_songs,
       COALESCE(verified_pct, 0) AS artist_verified_pct,
       top_track AS artist_top_track,
       songs || CASE WHEN songs = 1 THEN ' song' ELSE ' songs' END || '  ·  top: ' || top_track AS artist_text
FROM agg
ORDER BY total DESC
LIMIT 10;

REVOKE ALL ON v_top_artists FROM PUBLIC, anon, authenticated;
