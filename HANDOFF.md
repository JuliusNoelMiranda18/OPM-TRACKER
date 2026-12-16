# OPM Breakout Tracker: handoff for Stage 4 (dashboard) and Stage 5 (weekly alert), 2026-12-17

For the next agent. Start by reading `CLAUDE.md` (the loop and rules), then `OPM/00 Home.md`, `OPM/01 Project/Plan.md`, `OPM/01 Project/Progress.md`, `docs/tableau-plan.md`, `docs/tableau-page1-design.md`. Stages 1 to 3 are done. This file covers only what is left in Stages 4 and 5 (Stage 6 docs comes after).

## Rules that apply (owner's, see CLAUDE.md and memory)
- Autonomous loop, no "go" gates. Senior dev (main session) briefs, reviews, decides, writes no code. Order: `coder` (must start with `ponytail: loaded`) -> review -> `qa` (data analyst: numbers vs DB, each page answers its question) -> `scribe` (vault) -> next. Test budget is spent: 8 of 8 planned tests exist; add none.
- Stop and notify only for: a check before something risky or new, owner-only steps, unresolved errors, a committable substage. Notification = PushNotification + osascript Mac notification + full text in chat.
- **Never commit or push.** Give a one-line commit message and each git command in its own one-line ```bash block.
- Never enter or request passwords/keys. Never post to Discord for real without the owner's yes (`DISCORD_WEBHOOK_URL` is already in the owner's local `.env`).
- Owner dislikes long messages: short, plain, table when useful. Owner is busy, so do everything that needs no owner input first.

## Architecture (as built)
Daily GitHub Actions run (kworb + YouTube -> Supabase Postgres) -> step `python -m src.sheets_export` writes 7 views to the Google Sheet "OPM dashboard data" (tabs v_overview_daily, v_opm_share, v_verified_opm, v_breakout_watch, v_breakout_precision, v_artist_tracks, v_data_health) -> Tableau Public reads the Sheet as an extract ("Keep my data in sync") -> dashboard. Weekly: `src/weekly.py` -> breakouts -> Groq recap -> code check -> Discord. Verified OPM = Filipino artist or Tagalog lyrics, confirmed; a Groq label alone never verifies.

## Git state
Committed and pushed through `9702932` (sheets export, Stage 5 modules, workbook builder). Pending for the owner: one cleanup commit removing `dashboards/.~opm-tracker__15370.twbr` (Tableau temp file that got committed; `git rm --cached`, plus the .gitignore and doc changes). `sql/views/v_verified_opm.sql` has an old uncommitted edit from before this session: ask the owner commit or leave.

## STAGE 4: what is left

Done: 4.1 views, 4.2 read-only role, 4.5 owner setup (Tableau Public app, Sheet, service account; GitHub secrets GSHEET_ID and GOOGLE_SERVICE_ACCOUNT_JSON work, run #11 green), 4.6 sheets_export + daily step (committed), 4.7 Page 1 workbook built and statically QA'd.

### 4.7 Page 1 (Trending): owner sign-off pending
- Built by `scripts/build_workbook.py` -> `dashboards/opm-tracker.twbx` (Hyper extract inside; Tableau Public refuses non-extract data, error 3C242D89). Run with `~/.venvs/cwtwb/bin/python scripts/build_workbook.py export` then `build`. cwtwb 0.29.0a4 (community, AGPL) and tableauhyperapi live only in `~/.venvs/cwtwb`; not in requirements.txt; no MCP; never use its Tableau Cloud upload or set TABLEAU_* vars.
- Design v2 (dark, card-based, green accent for verified OPM, "Spotify vibe" but formal): spec in `docs/tableau-page1-design.md` (v2 section). Expected numbers for Dec 14: verified OPM share 65.2%, total streams 48.6M, verified songs 125; top 10 = 8 verified, top 50 = 38, top 200 = 125.
- Owner opens `open -a "/Applications/Tableau Public (Apple silicon).app" /Users/jouleused/Desktop/OPM-TRACKER/dashboards/opm-tracker.twbx`, clicks the Trending tab, sends a screenshot. Fix what regeneration can fix; for in-app tweaks (tooltip colour, row-header width, header colours, white strips, fonts) give exact clicks.
- Page 1 gaps: no "biggest climbers this week" list (needs 7 days of live data, fills from about Dec 16 on); no one-line takeaway under the title.

### Decision needed BEFORE 4.8 (blocker)
The tier chart ("Verified OPM by chart tier", Top 10 / 50 / 200) uses a `tier_mix` table derived INSIDE the extract by build_workbook.py. The Google Sheet has no such tab, so swapping the data source to the Sheet would break it. Recommended fix: add a view `v_tier_mix` (sql/views/), add it to VIEWS in `src/sheets_export.py`, grant it in the looker_role SQL (and its REVOKE line), run the daily export, then rebuild the workbook against it. Also the Dec 7 gap: the builder adds a NULL row so the line shows a gap; the Sheet does not, so handle it with a Tableau date scaffold or accept a bridged line and say so.

### 4.8 Publish Page 1 (owner, click by click; give the steps)
Tableau Public: connect Google Drive -> "OPM dashboard data" (tabs v_overview_daily, v_opm_share, v_tier_mix), Data > Replace Data Source, extract, File > Save to Tableau Public As, tick "Keep my data in sync". Next day confirm the refresh happened alone. Then set the GitHub secret/variable DASHBOARD_URL.

### 4.9 Pages 2 to 5 (none built; only planned in `docs/tableau-plan.md`)
Same dark style as Page 1 (the v2 spec only covers Page 1: extend it with the same card, colour, type rules; failure colour on page 5 is #FF5A5F). Every page gets a one-line takeaway under the title. Data analyst QA per page against the DB.

| Page | Question | Source tabs | Open points |
|---|---|---|---|
| 2 Verified OPM | Which verified songs lead and how fast is verified OPM growing? | v_verified_opm | Content not final: ranked verified list, verified streams per day, "new entries this week". |
| 3 Breakouts | What broke out this week and did the flags hold up? | v_breakout_watch, v_breakout_precision | About 35 breakouts a week: show a top-N, not a dump. Precision stays empty until about Dec 22. The YouTube-leads-Spotify finding has no tab in the Sheet yet (needs a view). |
| 4 Artists | How is one artist doing across tracks? | v_artist_tracks | Needs a default artist or it mixes everyone. |
| 5 Pipeline | Is the data trustworthy today? | v_data_health | Data has one issue summary per run, so no "issues by check" chart unless a view is added. Show run status, rows, freshness, known gaps (Dec 7 missing, backfill Nov 6 to Dec 5 excluded from totals). |

### 4.10 Final publish (owner), about Dec 22
When precision, YouTube condition and lead-lag have data: publish all pages, screenshots into `dashboards/`, README link. Then the owner's learning checkpoint: explain the calculated fields (replaces the old 4.3 checkpoint).

## STAGE 5: what is left

Done and committed (mocked, never posted to Discord): 5.1 `src/discord.py`, 5.2 `src/recap.py`, 5.3 `src/evaluate.py`, 5.4 `src/weekly.py` + `.github/workflows/weekly.yml`, 5.6 `eval/questions.json` + question runner, 5.8 tests (`tests/test_evaluate.py`, `tests/test_weekly.py`; pytest 8/8). Module notes are in `OPM/03 Modules/`.

### How it works
Wednesday 01:30 UTC (09:30 Manila): judge the most recent Sunday (Manila) by cutting chart and videos to date <= that Sunday before `breakout.flag_breakouts`; if no chart row for that Sunday, exit 1 "not loaded yet". The chart is about 2 days late, so the Sunday chart arrives with Tuesday's daily run: hence Wednesday. Guard against reposting: `ai_recaps.posted` for the week_start; after a real post it is always set (placeholder row model 'none' when there is no recap). Groq (openai/gpt-oss-120b, fallback openai/gpt-oss-20b): one small call per week with pre-computed numbers only, JSON out; code checks every number (`evaluate.check_figures` plus `check_text_numbers`); recap shown only if accuracy >= 0.9 else "Recap withheld". Discord: allowed_mentions parse [], `@` stripped, 1,900-char chunks, URL never printed. `--dry-run` runs everything in a rolled-back transaction (the Groq call is real). A scheduled run has no dry_run input, so it posts for real; the manual run's dry_run input defaults to true.

Message shape (dry run, week of Dec 7 to 13): header with period and "as of Sunday Dec 13", Market line (verified OPM share 64.4%, total streams 47,614,837), "Trending (top 5 of 35 breakouts)" with [OPM] tags, "Verified OPM breakouts (26 total)" listing verified ones not already shown, optional recap, optional "Full dashboard: <DASHBOARD_URL>".

### Left to do
1. **Weekly workflow never ran on GitHub.** Owner: Actions -> weekly -> Run workflow with dry_run ticked (no Discord secret needed); read the log; fix whatever fails.
2. **5.5 (owner):** add GitHub secret `DISCORD_WEBHOOK_URL` (GROQ_API_KEY and SUPABASE_DB_URL secrets already exist), later `DASHBOARD_URL` after 4.8. Do not let the owner add it until they are ready for a real Wednesday post. First real post, then run again: it must not repost. Preferably a private test channel.
3. **Stage 5 manual check** from Plan.md (the above run with dry_run true, then false).
4. **Eval accuracy for the README:** only week 2026-11-30 (judged Dec 6, source daily) qualifies, so label "small sample, 1 week". 15 questions in `eval/questions.json`; smoke run 3/3, all 15 resolve in SQL. Run `python -m src.evaluate --questions` for real (15 Groq calls, 8 s apart, free tier 8K tokens/min) once more live weeks exist (about Dec 22 and later); per-track questions name specific tracks, so each new week needs its own entries. Caveat for the README: 7-day baselines for Dec 6 reach into backfill rows.
5. **5.7 learning checkpoint (owner, do not do it for them):** read the logged wrong answers and write a 3-sentence finding; needs the real eval run first.

## Facts and gotchas
- Backfill rows (Nov 6 to Dec 5) are survivorship-biased: dashboard daily totals and shares must filter `source <> 'backfill'`. Dec 7 was never collected (show as a gap). Latest chart date in the DB at the time of writing: 2026-12-14 (Monday); 2026-12-13 is the Sunday just judged.
- Google key file `~/opm-sheets-key.json` is outside the repo; `.env` has GSHEET_ID, GOOGLE_SERVICE_ACCOUNT_FILE, DISCORD_WEBHOOK_URL.
- Daily GitHub runs start at odd times (7:53 AM to 2:20 PM Manila although cron is 13:00 UTC); cause unknown.
- Python 3.15 in `.venv` (project) and `~/.venvs/cwtwb` (Tableau tooling). `gh` CLI is not installed on the owner's Mac.
- The vault `OPM/` and `CLAUDE.md` are gitignored; the scribe keeps the vault current (Stage 5 is already recorded, including 5 fix notes).
