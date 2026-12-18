# Handoff: Dashboard Pages 3, 4, 5 (Breakouts, Artists, Pipeline health)

Self-contained brief for agents building the rest of the Tableau dashboard. Written 2026-12-19. Read `CLAUDE.md`, `OPM/00 Home.md`, `OPM/01 Project/Plan.md` and `Progress.md` first, then only the notes listed in section 4. The old `HANDOFF.md` is separate and stays untouched.

## 1. Goal and roles

Goal: three more dashboard pages in the same workbook, `dashboards/opm-tracker.twbx`, built by `scripts/build_workbook.py`, one substage at a time (never one-shot). Portfolio project for a PH data internship; recruiters open the public link without logging in.

| Role | Who | Job in this work |
|---|---|---|
| Senior dev | Main session (Opus) | Briefs each substage, reviews the diff, diagnoses failures, reports. Writes no code, tests or vault logs |
| Coder | `coder` (Sonnet) | Writes code with `ponytail`; report must start `ponytail: loaded`. Applies approved fixes |
| QA (data analyst) | `qa` (Sonnet) | Runs the work, checks the objective, checks numbers against the database, and that each page answers its question with recruiter-expected fundamentals. Reads owner screenshots; never changes code |
| Scribe | `scribe` (Sonnet) | Updates the vault (module notes, Code Map, Test Log, Fix Log, Plan ticks, Progress, Decisions) |
| Owner | Human | Does ALL commits and pushes, takes ALL Tableau screenshots, does every in-app Tableau step. Agents never open Tableau or capture the screen |

Loop per substage: brief, coder, review, QA (one real run plus at most 3 checks), scribe, commit notification if committable, next. Each subtask gets fresh agents.

## 2. State now (2026-12-19)

| Item | State |
|---|---|
| Page 1 "Trending" | Published: https://public.tableau.com/app/profile/julius.noel.miranda/viz/opm-tracker/Trending . Source is the Google Sheet "OPM dashboard data", filled daily by `src/sheets_export.py` |
| Sync check | Pending: owner checks on 2026-12-20 that "Data as of" moves past Dec 15. If not, fallback is a daily republish or a file source |
| `DASHBOARD_URL` GitHub secret | Pending (owner). `weekly.yml` reads it |
| Page 2 "OPM Muna!" | IN PROGRESS (another agent). Adding views `v_opm_depth`, `v_verified_growers`, `v_verified_new`; the Sheet becomes 12 tabs. Page 1 bottom chart changes from the verified-share line to "Total daily streams, top 200"; the share line moves to Page 2 |
| `v_breakout_precision` | Empty until about 2026-12-22 (first check date 12-20, chart arrives about 12-22) |
| Lead-lag (`src/leadlag.py`) | 0 pairs so far; lag 0 expected about 12-18, all lags about 12-25 |

**Order of work (one writer per file):** the SQL views and Sheet tabs for Pages 3-5 (new files in `sql/views/`, plus entries in `VIEWS` in `src/sheets_export.py`) may start now, one page at a time. Do not touch `scripts/build_workbook.py` for Pages 3-5 until the owner has committed Page 2: only one agent edits it at a time. (Page 2 views `v_opm_depth`, `v_verified_growers`, `v_verified_new` are done and live; the Sheet has 12 tabs; `v_verified_new` is unused.) Page 3's lead-lag columns in section 6 are a guess: read `src/leadlag.py` and its module note first.

**Building the workbook pages 3-5 must wait until Page 2 is committed by the owner.** They reuse Page 2's helpers in `scripts/build_workbook.py` (page assembly, card, legend and footer builders, the generalised view list). Do not fork or duplicate them; if a helper is missing, extend it in the same file. Check `git log` and the Page 2 module note before starting.

## 3. Page design rules to copy (from Page 1, `docs/tableau-page1-design.md`)

| Rule | Detail |
|---|---|
| Canvas | 1200 x 800 dark dashboard, no scrolling |
| Fonts | "Tableau Semibold" for titles, "Tableau Book" for everything else (`HEAD_FONT`, `FONT`) |
| Colours | Canvas `#121212`, card `#1C1C1E`, line `#2C2C2E`, text white, secondary `#B3B3B3`. Verified = green `#1ED760`, not verified = gray `#5A5A5E`. Failure red `#FF5A5F` only on the health page |
| Structure | Header (title, subtitle, right side "Data as of ..."), content cards, one legend row, footer (source and caveats) |
| Cards | Short question-style titles ("Top 10 today"), units in the title, 12 px edge, 8 px gutters, card padding 12 |
| Content | Concise, no unneeded text. One question per page. Top-N, never dumps. No redundancy with other pages (Page 1 = what is trending, Page 2 = OPM depth and share) |
| Daily figures | Exclude `source = 'backfill'` |

## 4. Tooling and workflow

| Item | Detail |
|---|---|
| Python | Venv `~/.venvs/cwtwb/bin/python` (cwtwb 0.29.0a4 plus `tableauhyperapi`). Never the project `.venv`; neither package goes in `requirements.txt` |
| Commands | `~/.venvs/cwtwb/bin/python scripts/build_workbook.py export` (database views to `data/cache/tableau_pages_1.xlsx`), then `... build` (xlsx to Hyper to `dashboards/opm-tracker.twbx`, validated locally against the Tableau schema) |
| Hyper table names | = Sheet tab names = view names, so a data-source swap needs no renaming |
| Sheet workflow | Build uses a Hyper extract (Tableau Public refuses live connections and plain xlsx, error 3C242D89). The owner then does Data > Replace Data Source onto the Sheet once (applies to all sheets). Never patch a Google Drive connection into the twb (rejected) |
| DB access | `src.db` read-only SELECT. Never write to the database from the build script |

cwtwb and Tableau gotchas (from the vault notes):
- Every zone needs an explicit `fixed_size`; Tableau ignores cwtwb percentage weights. Heights sum to 784 (800 minus 16).
- Fields used only in `label_runs` do not render. Use ONE combined string calc per label.
- `fontalignment` "0" = left.
- Axis number formats are unreliable. Put units in card titles ("streams, millions", "%, axis from 55%").
- A "1 null" badge needs in-app right-click > Hide Indicators.
- Colours are stored per data source, so Replace Data Source loses them; the owner re-sets them (Edit Colors).
- Bar labels may start on the bar: in-app Label > Alignment > left.
- Dec 7 was never collected: line charts bridge it; say so in the footer.
- Stay within the vault notes: [[Module - build_workbook]], [[Module - views]], [[Module - sheets_export]], [[Fix - Tableau renames Sheet columns and reads whole numbers as integer]].

## 5. CRITICAL: Tableau Sheet naming rule

Tableau renames Sheet columns on read. The extract must carry the names and types Tableau will produce, or every calc turns red after Replace Data Source.

| Rule | Detail |
|---|---|
| Captions | `_` becomes a space, each word Title Case: `days_on_chart` = `Days On Chart`, `rank_change_7d` = `Rank Change 7D`, `opm_label` = `Opm Label` |
| Duplicates | A column name already seen in an earlier table gets a suffix from the later table's name, `_` as `!`, Title Case: `Date (V!Opm!Share)`, `Chart Date (V!New!Songs)`. The first table keeps the plain name |
| Implementation | `caption(table, col, taken)` in `scripts/build_workbook.py` is applied to every Hyper column. All formulas, shelves, filters, sorts, axes and relationship keys must use these captions. Table order decides which table keeps the plain name |
| Types | Whole-number columns must be BIGINT in the Hyper, even with NULLs (Tableau reads the Sheet as integer). `xlsx_to_hyper` does this automatically for float columns holding only whole numbers. Otherwise "(1)" copies appear. Caveat: a genuinely decimal column that is all whole numbers would also become BIGINT |
| New view | Needs (a) a tab in `VIEWS` in `src/sheets_export.py`, (b) the REVOKE line in its SQL and a GRANT in `sql/looker_role.sql`, (c) an entry in `VIEWS` in `build_workbook.py`, (d) a relationship in the Tableau data model, joined on a date or key column. Add the sheet tab and rerun the export before the owner swaps the source |

Check each new column's caption by listing the Hyper columns after build; do not guess.

## 6. Per page plan (all proposed, confirm with owner before building)

Real column names below come from the SQL files. Captions follow section 5.

### Page 3: Breakouts

| Item | Proposal |
|---|---|
| Question | Which songs are taking off, and do the flags turn out right? |
| Cards (proposed) | (1) "Flagged this week" top list: track, artist, reason, growth_z, rank_change_7d, verified colour. (2) "Do flags hold up? (still charting after 14 days, %)" bars by week. (3) "Does YouTube lead Spotify? (days)" lead-lag bars. Small header line with counts (flagged songs, verified share of flags) |
| Source views | `v_breakout_watch`: `week_start`, `judged_date`, `track_key`, `track`, `artist`, `opm_label`, `opm_verified`, `rank`, `streams`, `reason`, `growth_z`, `rank_change_7d`, `yt_views_change_7d`, `yt_check_applied`. `v_breakout_precision`: `week_start`, `judged_date`, `check_date`, `flagged`, `still_charting`, `precision` |
| New view or tab | `v_breakout_watch` and `v_breakout_precision` are already Sheet tabs. A lead-lag view is NEW (proposed): output of `src/leadlag.py` as `lag_days`, `correlation`, `pairs` (confirm the shape against the module note first; `leadlag.py` is read-only and must stay that way). Adding it means a view or a small exporter plus a Sheet tab |
| Data caveats | Precision is empty until about 12-22; lead-lag has 0 pairs until about 12-25. Design an honest empty state ("first check on Dec 22", footer "small sample, N weeks"). `yt_views_change_7d` is NULL on all 23 current rows. 23 flags is a lot, so show top 10 by `growth_z` |
| QA checks vs database | Flag count equals `v_breakout_watch` row count (23 as of 12-19); top 10 order and values match; precision per week equals `still_charting / flagged` recomputed from `breakouts` and `fact_chart_daily`; empty state shown when the view is empty; weekly Discord alert flags agree with the page |

### Page 4: Artists

| Item | Proposal |
|---|---|
| Question | How is one artist doing, and who are the top artists? |
| Cards (proposed) | (1) Artist picker (parameter or filter), with a default artist so the page never loads empty. (2) "Streams by day, <artist>" line. (3) "Tracks on the chart" top-N: best rank, peak streams, days on chart. (4) Optionally "Top 10 artists by streams today" if not redundant with Pages 1-2 |
| Source view | `v_artist_tracks`: `artist`, `track`, `track_key`, `date`, `rank`, `streams`, `opm_label`, `opm_verified`, `source` (about 6,962 rows; includes backfill, so filter `source <> 'backfill'` or show backfill only if clearly marked) |
| New view or tab | Default-artist parameter on `v_artist_tracks`: proposed as a Tableau parameter whose default is the top artist on the latest chart day (no extra view needed if it can be a static value; otherwise a small view `v_top_artist`). Decide with the owner: the default is stored in the workbook, so it goes stale unless it is generic (for example the artist with most streams, recomputed each export) |
| Data caveats | Artist is the credited string, so collaborations ("A, B") split inconsistently; name collisions possible (same-name foreign artists). Dec 7 missing. Re-entries show no movement |
| QA checks vs database | For the default artist and one more: track count, peak streams, best rank and a chosen day's streams match `fact_chart_daily`; no backfill rows in daily lines; picker lists only artists in the data |

### Page 5: Pipeline health

| Item | Proposal |
|---|---|
| Question | Can I trust this data today? (Is the pipeline healthy and fresh?) |
| Cards (proposed) | (1) Status line: latest run status, freshness ("chart date vs today"), rows loaded. (2) "Runs by day, rows loaded" bars, failed runs in red. (3) "Data quality issues by check" top list from `issue_summary`. (4) Short "How it is checked" note (validations before load, upserts) |
| Source view | `v_data_health`: `run_id`, `job`, `run_date` (Manila), `started_at`, `finished_at`, `status`, `rows_loaded`, `issue_count`, `issue_summary` |
| New view or tab | Existing tab `v_data_health` is enough for a first version. An optional split of `issue_summary` into one row per check would need a new view over `dq_log` (leave out `detail`; error text is not guaranteed masked) |
| Data caveats | `issue_count` counts `dq_log` entries, not affected rows. About 21 runs so far across jobs. `error_message` and `dq_log.detail` are left out on purpose, do not add them |
| QA checks vs database | Run count, failed-run count, latest status and `rows_loaded` per run equal `pipeline_runs`; issue counts equal `dq_log` per run; failure colour only on real failures |

QA on every page also checks: the page answers its question with the fundamentals a recruiter expects (clear title, units, as-of date, caveats, a sensible empty state), and nothing duplicates another page.

## 7. Owner steps after each page

1. Run `export` and `build` (or confirm the coder did), then open `dashboards/opm-tracker.twbx` in Tableau Public.
2. Take screenshots and give them to QA (agents never capture Tableau).
3. Commit with the commands the senior dev sends (one `git add`, `git commit`, `git push` each). The vault is gitignored; never commit it. Restore `sql/views/v_verified_opm.sql` if it is still corrupted: `git checkout -- sql/views/v_verified_opm.sql`.
4. One-time Data > Replace Data Source onto the Google Sheet (after the new tabs exist in the Sheet; run `python -m src.sheets_export` or wait for the daily run).
5. Re-set colours (green verified, gray not verified, red failures) via Edit Colors, and any cosmetic in-app fixes (Hide Indicators, label alignment).
6. Republish with File > Save to Tableau Public As, name `opm-tracker`, overwrite.
7. Open the public link and check each page.

## 8. Stop rules and rules

| Rule | Detail |
|---|---|
| Commits | Agents never commit or push. Owner only |
| Secrets | Never hardcode or commit keys; config only through `src/config.py` (`.env`) |
| Autonomous loop | No "go" gates. Notify the owner only for: (a) a design choice or risky step to confirm first (all "proposed" items above), (b) owner-only steps (publish, secrets, accounts, screenshots), (c) an error the loop cannot resolve, (d) a committable substage |
| Errors | Any crash, failed check or blocked step: stop, report, log in the vault, wait for approval before fixing. Never work around silently |
| Tests | Only the 8 in `Plan.md` (8/8 used). None for the dashboard, docs or setup |
| Code scope | Smallest change that meets the task. Reuse Page 2 helpers. Do not touch `HANDOFF.md` |
| Vault | Every new file, function or dependency goes in its module note (`OPM/03 Modules/`) and the Code Map in the same task. Every test or check run gets a row in `04 Fixes/Test Log.md`, including "Things tried that didn't work". Every error gets a note in `04 Fixes/` (from `Templates/Fix Template.md`) and a row in `Fix Log.md`. Tick `Plan.md` (4.9), update `Progress.md` (Key numbers) and `Decisions.md` |
| Plan | 4.9 covers Pages 2-5. After 4.9 comes the learning checkpoint (owner explains the calculated fields; never do it for them), then 4.10 (owner final publish about 12-22) |
