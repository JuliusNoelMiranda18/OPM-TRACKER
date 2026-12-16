# Tableau plan (2026-12-16)

Replaces the Data Studio build for 4.3. Design rules, colours and mockups in `dashboard-redesign-plan.md` and `dashboard-mockups.html` still apply (Roboto, one accent for verified OPM, sentence case, caveats on the page).

## How it works

Pipeline (daily, GitHub Actions) → writes the dashboard views to a Google Sheet → Tableau Public reads the Sheet and refreshes about once a day. Tableau Public can't connect to Postgres, so the Sheet is the bridge. I generate the workbook file with the cwtwb MCP; you open it once and publish.

## Your tasks

| # | Task | When |
|---|---|---|
| 1 | Install the free Tableau Public app and make an account | Before T2 |
| 2 | Google: create a blank Sheet "OPM dashboard data"; in Google Cloud create a project, enable the Sheets API, make a service account, share the Sheet with it, download its key | Before T1 |
| 3 | Add two GitHub secrets: the service account key, and the Sheet ID (I give click-by-click steps) | Before T1 |
| 4 | Approve adding the cwtwb MCP (I review its code first) | Before T2 |
| 5 | Open the generated file, sign in to Google, Save to Tableau Public with "Keep my data in sync" ticked | T2, then once at the end |
| 6 | Next day: check the dashboard shows the new day without you doing anything | After T2 |

## Stages

| Stage | What | Who |
|---|---|---|
| T0 | Your tasks 1 to 4 | You |
| T1 | Pipeline step: after the daily run, write the 5 views to the Sheet, one tab each | Coder |
| T2 | One-page test: Page 1 only. Publish, wait a day, confirm it refreshes | Coder (file), You (publish) |
| T3 | Build pages 2 to 5 | Coder |
| T4 | Final publish about Dec 22 (when the precision and YouTube data exist), screenshots to `dashboards/`, README link | You, Senior dev |

If cwtwb can't point a workbook at Google Sheets, you switch the data source once in the app (about 1 minute); every later version keeps it.

## Pages: fundamentals and edge

| Page | Question | Fundamentals (what a recruiter expects) | Small edge | Problem |
|---|---|---|---|---|
| 1 Trending | What is the Philippines streaming now? | 3 scorecards (total streams, verified OPM share at least, breakouts this week), daily streams trend split OPM vs rest, top 10 table with 7-day move | Week-over-week growth calc; share shown as a minimum with the definition on the page | Only about 6 chart days (Dec 6, 8 to 12); the trend is short until more days arrive |
| 2 Verified OPM | Which Filipino songs are winning? | Verified OPM share, verified songs count, ranked table with 7-day growth, fastest risers bar | "New entries this week" count | Small list (verified is hand-confirmed), so the table is short |
| 3 Breakouts | Which songs are taking off, and do the flags mean anything? | This week's flagged table with the reason, scatter of climb vs spike with the two rule lines, precision card | A parameter so viewers can change the spike threshold; lead-lag finding (does YouTube lead Spotify?) once it exists | Precision is empty until about Dec 22; YouTube condition starts about Dec 15 to 16 |
| 4 Artists | How is one artist doing over time? | Artist picker, best rank, songs charted, streams per song, rank per song (reversed axis), song table | Click a song in the table to filter the charts | Needs a default artist or it mixes everyone |
| 5 Pipeline | Can today's numbers be trusted? | Latest run status, success rate, runs per day, run table with issues | Failed runs shown, not hidden | The view has one issue summary per run, not issues by check, so no "issues by check" bar |

## Problems to know

| Problem | What to do |
|---|---|
| History is thin (backfill rows are biased and excluded) | Build now, publish the final version about Dec 22 |
| cwtwb is alpha and untested with Tableau Public or Google Sheets | T2 is the test before building everything |
| Refresh is about once a day, from older Tableau posts | T2 confirms it |
| Data is not live | Fine: chart data changes once a day and is already about 2 days late |
