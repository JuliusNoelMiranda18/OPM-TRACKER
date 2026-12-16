# OPM Breakout Tracker: handoff (updated 2026-12-16)

> **2026-12-16: the dashboard moved from Looker Studio to Tableau Public (fed by a Google Sheet).** Read `docs/tableau-plan.md` first. The Data Studio section below is historical (page 1 stays as is). New Stage 4 tasks are 4.5 to 4.10 in `OPM/01 Project/Plan.md`. The loop is autonomous now (no "go" gates; stop only for owner checks, owner-only steps, unresolved errors). Never commit or push: send a commit message plus commands when a substage is committable.


Start a new session by reading `CLAUDE.md`, then `OPM/00 Home.md`, `OPM/01 Project/Plan.md`, `OPM/01 Project/Progress.md`. Follow the CLAUDE.md loop: one substage at a time, brief, "go", coder, review, QA, scribe, notification. Never write code yourself as senior dev.

## Where we are
- Stage 1 to 3 done and committed. Stage 4 (dashboard): 4.1 views and 4.2 connection committed (HEAD `4a14f4c`). **4.3 is in progress**, nothing uncommitted in git (the vault `OPM/` is gitignored).
- Product shape: main view is all PH trending songs; a special section ranks **verified** OPM songs (Filipino artist or Tagalog lyrics, confirmed; a Groq answer alone never verifies).

## 4.3 Data Studio report (built for the owner in the built-in browser)
- Report "OPM Breakout Tracker Report", URL: `https://datastudio.google.com/reporting/aa66708d-f86d-47d7-83c7-caaea2bceea6/page/zdCFG/edit`. **Not shared.** Sharing ("anyone with the link can view") is 4.4 and needs the owner's explicit yes.
- **Page 1 (PH Trending) done**, from `v_overview_daily`: scorecards Total streams, Verified OPM share (at least), Songs on chart; "Latest chart date" card; latest-day song table (filter "Latest chart day"); daily streams line chart with filter "No backfill" (exclude `source` = `backfill`); title and note "Spotify rankings arrive 2 days late". Figures matched the DB on Dec 6.
- **Page 2 added but empty.** The PostgreSQL connector form is open; the **owner must fill it in** (host/port/database, user `looker_reader.<project id>`, their `looker_reader` password, tick Enable SSL and upload `~/Desktop/prod-ca-2021.pem`, client auth unticked), then pick `v_verified_opm`, Add, Add to report. Never type or ask for the password.
- Still to build: Verified OPM page (`v_verified_opm`), Breakout Watch (`v_breakout_watch`: flagged table, Spotify vs YouTube line for a chosen song, "breakouts this week" card), Artist Drill-down (`v_artist_tracks`), Data Health (`v_data_health`; Plan says a bar of issues by check but the view only has a per-run `issue_summary` string, so adjust or tell the owner). Each needs its own data source (owner types the password).
- Then 4.4: owner shares the report, screenshots go to `dashboards/`, Stage 4 manual check. Stage 5 (alert, recap, eval, `DISCORD_WEBHOOK_URL` secret) and Stage 6 (docs) after.

## Browser tips (Data Studio in the built-in pane)
- Use `resize_window` 1400x900. Clicks on the canvas fail ("frame owner is CSS-transformed") when the canvas is scaled; the page often works right after resizing and screenshots only repaint after a small resize (for example 1380 then 1400).
- A filter's value must be typed and the **suggestion clicked** before Save, or it saves empty.
- Dragging a field from the Data panel onto a field chip replaces it. Autosave works; reload to verify.
- Reset the viewport (`resize_window` preset desktop) when done.

## Data collection status (checked 2026-12-13)
- GitHub Actions `daily` runs on schedule (`0 13 * * *`); runs #3 to #7 are "Scheduled" and green, one per day Dec 9 to 13. Start times are odd (7:53 AM to 2:20 PM Manila, not 9 PM); cause unknown, logged as a note only.
- Chart days in DB (non-backfill): Dec 6, 8, 9, 10, 11 (Spotify is about 2 days late). Dec 7 never collected, Dec 8 evening run never fired; neither can be backfilled.
- YouTube views refresh daily; each run logs a `missing_youtube` info note (not yet investigated).
- Backfill rows (Nov 6 to Dec 5) are survivorship-biased: never use them for daily totals or OPM share trends.
- Expected: breakout YouTube condition about Dec 15 to 16 (needs 8 dates), lead-lag about Dec 18, precision about Dec 22. Before the YouTube condition switches on, revisit it: it compares views across different weekdays, and a missed day removes all flags.
- 23 songs flagged for week 2026-11-30 (19 rank_climb, 4 growth_z). Thresholds stay 2 sigma / climb 20 (owner skipped 3.4).

## Rules that bite
- Owner does all commits and pushes. Never print `SUPABASE_DB_URL` or any key. No passwords, hostnames or project ids in the vault.
- Kworb: robots.txt, one request at a time, pause, generic User-Agent. No extra YouTube keys to dodge quota.
- Any error: stop, report, log in the vault, wait for approval.
- Known weak spots: 8 verified songs rest on same-name MusicBrainz matches; GitHub disables schedules after 60 days of repo inactivity.
- Vault not yet updated for: the schedule-works finding (record the missed-run Fix note as resolved) and page 1 completion/page 2 start.
