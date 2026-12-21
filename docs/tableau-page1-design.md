# Page 1 (Trending) design spec, 2026-12-17

Replaces the colours and layout in `dashboard-redesign-plan.md` section 3 for the Tableau build. Mode: Operate (a reader scans numbers and a table; clarity beats decoration). Sources: owner's screenshots of the first build, Tableau's own dashboard best practices (one story per dashboard, big numbers for the key KPI, few colours, test as the reader), and the impeccable, ui-ux-pro-max and emil-design-eng checks.

## What was wrong in the first build

| Problem | Why it hurts |
|---|---|
| Share shows 0.6521 | A ratio, not a percent. The headline must read 65.2%. |
| Each KPI has a sheet title and a label that say nearly the same thing | Double labels, noise |
| KPI row left-heavy, right third empty | Unbalanced, looks unfinished |
| Red for the main number and the OPM area | Red reads as alarm or loss. The page is good news (about two thirds of streams). |
| Giant stacked area, 40% of the page | Totals move about 2% a day, so it looks like two flat bands and says nothing. The table is what answers the page question. |
| Area fill is see-through salmon, axis title "streams" rotated, x title "Day of date [December 2026]" | Default Tableau leftovers |
| Table headers "Max. 7-day move", two empty columns | Aggregation names leak, blanks look broken |
| Centered 34 px title, 1180 px tall page | Needs scrolling, nothing aligns to a left edge |
| No as-of date | A reader can't tell how fresh it is |

## New design

**Canvas:** fixed 1200 x 800, no scrolling. Background `#FAFAF8`. 24 px outer padding, 16 px between blocks, everything on one left edge.

**Colours (one accent):** ink `#16181B`, secondary `#5F6368`, line `#E3E3DF`, other `#C9CAC6`, accent (verified OPM) deep teal `#0B6E66` (5.6:1 on the canvas). Red is kept for page 5 "failed" only, `#B3261E`.

**Type:** "Tableau Semibold" for the title and card titles, "Tableau Book" for everything else (both ship with Tableau and render on Tableau Public). Title 24 px medium, left-aligned. Question line 14 px secondary. KPI number 40 px medium, label 12 px secondary above it. Table 12 px. Notes 11 px secondary.

**Layout, top to bottom**
1. Header: "Trending" (left) and "What is the Philippines streaming right now?" under it. At the right, the as-of line: "Chart date Dec 14, 2026" (from the data, not typed).
2. KPI row, three equal blocks separated by 1 px line dividers, no sheet titles, one label each:
   - "Verified OPM share of streams, at least": **65.2%** in teal, small line "+0.8 pts vs previous day".
   - "Total streams": **48.6M** in ink, "+2.1% vs previous day".
   - "Verified OPM songs in the top 200": **125** in ink, "+3 vs previous day".
3. Two columns below, same height:
   - Left (about 60%): "Top 10 songs on the chart" table: Rank, Track, Artist, Streams (right-aligned, full numbers), OPM status shown as the word "Verified" in teal or blank. Light row lines only, no header fill. The two 7-day columns are left out until the data has them (about Dec 16 onward); keep them in the data source.
   - Right (about 40%): "Verified OPM share of streams, by day" as a line with end-of-line label ("65.2%"), y axis zoomed to 55% to 75% and the chart title says "axis starts at 55%". Dec 7 is bridged by the line (the Sheet has no row for it; the footer says it was not collected). Replaces the stacked area.
4. Footer, 11 px: the source and caveat line, plus "Dec 7 was not collected."

**Tooltips:** two lines only, bold name then value, no field-name boilerplate (`Day of date`, `Verified OPM`). **Hover:** Tableau's default highlight on the table row and line point only. **Motion:** none (static Tableau page; nothing to animate).

**Checks the QA must make (data analyst):** every number equals the database figure from the 4.7 QA table; percent is shown as percent; the line chart axis is labelled as zoomed; no empty columns; nothing needs scrolling at 1200 x 800; one accent colour used only for verified OPM.

## What cwtwb may not be able to set

List anything it can't (fonts, container padding, dividers, tooltips). The owner tweaks those in the app; keep the list short and exact.

---

# v2 (2026-12-17, after the owner opened v1): dark, card-based, music-app feel

Owner feedback on v1: bland, only the numbers have colour; table shows "..." for long track and artist names; empty areas. Wants formal but styled, a music-streaming (Spotify-like) feel. Not a copy of any brand: dark neutral canvas, one green accent, cards, big type.

## Palette (replaces v1)

| Role | Hex | Use |
|---|---|---|
| Canvas | `#121212` | Dashboard and every sheet background (set each layer, Tableau has no dark mode) |
| Card | `#1C1C1E` | Background of each card zone (KPIs, chart panels) |
| Line | `#2C2C2E` | Gridlines, row dividers, card edges |
| Text | `#FFFFFF` | Numbers, titles, track names |
| Secondary | `#B3B3B3` | Labels, axis text, artist names (7.9:1 on card) |
| Accent | `#1ED760` | Verified OPM only: bars, line, number, the word "Verified" |
| Other | `#9A9AA0` (was `#5A5A5E`, 4.14) | Non-verified bars and everything else |
| Failed (page 5) | `#FF5A5F` | Failures only |

## Layout (1200 x 800, no scrolling, 24 px padding, 16 px gaps, every card same inner padding 16)

1. Header band (no card): "Trending" 28 px white, question line 14 px secondary, chart date right-aligned secondary.
2. KPI row: 3 cards. Label 12 px secondary, number 44 px white (share in accent green), "vs previous day" line 12 px secondary with +/- sign.
3. Main row (same height):
   - Left card, 60%: **"Top 10 on the Philippines chart"** as a horizontal bar chart, NOT a text table. Rows = "Track  ·  Artist" in full (give the label column enough width, wrap or shorten only with a trailing ellipsis as a last resort, never cut the artist), bars = streams, bar colour = Verified OPM (green) vs Other (grey), data label at bar end with streams in millions (1.6M), rank number as a prefix ("1  Alice · GDEE"). Sort by rank. This replaces the truncated table and fills the card.
   - Right column, 40%, two stacked cards:
     a. **"Verified OPM share of streams, by day"**: green line on card, zoomed axis 55% to 75% with the zoom stated in the title, end label (65.2%), Dec 7 bridged (footer says not collected).
     b. **"Verified OPM by chart tier"**: 100% stacked horizontal bars for Top 10, Top 50, Top 200 (latest chart day, from `v_overview_daily`: rank <= 10 / 50 / 200), green = verified, grey = other, labels show "8 of 10" style counts or percentages. Answers "is OPM stronger at the top of the chart?".
4. Footer 11 px secondary: source and caveat, "Dec 7 was not collected."

## Rules
- Accent green appears only where it means verified OPM. Everything else is white, grey or card colour.
- No default Tableau leftovers: no rotated axis titles, no "Day of date", no field-name boilerplate in tooltips. Tooltips: dark background if settable, two lines.
- Every label fully readable at 1200 x 800: check track and artist names of the top 10 (longest: "Libu-Libong Buwan (Uuwian) · Kyle Raphael", "Yakap 2018 · Panty Droppaz League").
- Dark means every layer: dashboard, zones, worksheets, axes, headers, tooltips, legends. List any layer cwtwb cannot set.
- Colour contrast at least 4.5:1 for text; do not rely on colour alone (the legend or label says Verified vs Other).

## QA checks (data analyst)
Numbers match the 4.7 QA table; tier counts match a DB query on the latest chart day; bars sorted by rank; no truncated names; accent only on verified OPM; percent shown as percent; no empty card area bigger than a margin; no scrolling.

---

# v3 (2026-12-18, after the owner opened v2): "what is trending / new", not "how big is OPM"

Same dark style, palette and green-for-verified-OPM as v2. Built by `scripts/build_workbook.py`.

| Zone | Content |
|---|---|
| Header | Title "LSS Song of the Week", subtitle "What is the Philippines streaming right now?". Top right, wider: "Data as of Dec 15" and "The chart runs about 2 days late". |
| Market line (slim) | "Verified OPM share of streams (at least): 65.2% (+x pts vs previous day) · 125 of the top 200 songs are verified OPM". The 200 is typed text (the chart is always 200 songs). |
| 3 cards | Top 3 songs of the latest chart day: rank, green "● VERIFIED OPM" marker when verified, track, artist, streams in millions. Three fixed 400 px wide zones, 116 px high, track at 16pt so it fits one line. |
| Top 10 (left, big) | Bars = streams, green = verified. Row label "rank  track" (header width 300). Bar label = "artist  ·  streams  move", move: "▲ 3", "▼ 4", "–" (unchanged), "NEW" when days_on_chart <= 7 and no rank 7 days ago, blank when no rank 7 days ago. |
| Share by day (left, small) | Same line as v2, below the Top 10. |
| Biggest climbers (right) | Top 5 by rank_change_7d > 0 on the latest chart day, row label = track (header 260), bar label "artist  ·  ▲ 148  now #46". |
| New on the chart (right) | Top 5 by rank with days_on_chart <= 7 and no rank 7 days ago (rank_change_7d NULL). Row label = "#rank  track", bar label = "artist  ·  1.23M". A "How to read this page" card fills the rest of the right column. |

Empty case: climbers and new songs are views (`v_climbers`, `v_new_songs`, also Sheet tabs); with no rows they hold one placeholder row ("No climbers this week", "No new songs this week") with a zero bar. Tier mix chart and its table are removed. Daily figures exclude `source = 'backfill'`.

Page is 1200 x 900 with fixed pixel zones (Tableau ignored weights): header 80, market line 28, cards 116, body 636 (left Top 10 396 + share 240; right climbers 230 + new 230 + how-to 176), footer 40. Worksheets use fit Entire View.

---

# v4 (2026-12-18, after the owner opened v3.2): one card per question, one legend

Replaces the v3 zone table and the v3 page size. Same palette, green-for-verified rule, data and numbers. Removed: the three Top-n cards, "How to read this page", colour hints in chart titles. Page 1200 x 800 (fits a laptop window), root padding 8 + zone margin 4 = 12 px edge and 8 px gutters, card padding 12. Type: title 26, card titles 14, body 12-13, notes 11. Every zone has a fixed pixel size (sizes include the margin; heights sum to 784 = 800 - 16).

| Zone | Height | Content |
|---|---|---|
| Header | 64 | Left: "LSS Song of the Week" (26) over "What is the Philippines streaming right now?" (13, grey). Right (464 wide): "Data as of Dec 15" (14) over "Chart runs ~2 days late" (11, grey), right-aligned. |
| Market line | 28 | Existing "Market line text" sentence, one line. |
| Body | 438 | Left 734 wide: card "Top 10 today" (row label "rank  track", bar label "artist  ·  1.6M  ▲ 1", font 13, about 36 px per row). Right 450 wide: two cards of 219, "Biggest climbers (places up, 7 days)" (5 rows) and "New on the chart (bar = daily streams)" (up to 5 rows, placeholder row when empty). |
| Trend | 190 | Card "Verified OPM share of streams by day, % (axis from 55%)": share line, axis 55-75%, end label. |
| Legend | 24 | One text zone: green "■ Verified OPM", grey "■ Not verified", "▲▼ rank change vs 7 days ago", "NEW = first week on chart". |
| Footer | 40 | Two 11pt grey lines: source and "Dec 7 not collected"; Verified OPM definition, share is a minimum, re-entries show no movement. |

The tier chart is gone; the page reads only the four Sheet tabs `v_overview_daily`, `v_opm_share`, `v_climbers`, `v_new_songs`.

# Field names (4.8a, 2026-12-19): built to survive "Replace Data Source" to the Google Sheet

Tableau renames the Sheet's columns on connect, and calcs and shelves match fields by name. So the Hyper tables are written with Tableau's names (`caption()` in `scripts/build_workbook.py`) and every formula, shelf, filter, sort and axis uses them. Column types match Tableau's reading of the Sheet too (whole-number columns are BIGINT even when they hold NULLs), or Replace Data Source creates "(1)" copies.
- Rule: `_` becomes a space, each word is capitalised (`total_streams` = `Total Streams`, `rank_change_7d` = `Rank Change 7D`, `opm_label` = `Opm Label`).
- Duplicates: the later table's column gets ` (` + table name with `_` as `!`, title case + `)`: `Date (V!Opm!Share)`, `Chart Date (V!New!Songs)`. `v_overview_daily` keeps `Date`, `v_climbers` keeps `Chart Date`.
- The calc `Streams` was dropped: the raw column is now also called `Streams`, and Tableau maps by name.
- Table names are the tab names (`v_overview_daily`, `v_opm_share`, `v_climbers`, `v_new_songs`), unchanged.

# Page 2 "OPM Muna" (4.9a-2, 2026-12-19) and the Page 1 bottom card

Page 1 bottom card is now "Total daily streams, top 200 (millions)": line of `SUM(Total Streams) / 1,000,000` by day (calc `Streams daily M`), neutral gray-blue `#8FA3B8` (green is only for verified OPM), end value labelled ("47.6M"), axis 45 to 50 (daily totals sit at 47-49M), Dec 7 bridged. Legend and footer unchanged (they never mentioned the share line).

Page 2 is a second dashboard in the same workbook, 1200 x 800, same theme, fonts, padding and fixed sizes as Page 1. Data: tabs `v_opm_depth` and `v_verified_growers`, related to `v_overview_daily` on `Date` = `Chart Date (V!Opm!Depth)` / `Chart Date (V!Verified!Growers)`.

| Zone | Height | Content |
|---|---|---|
| Header | 64 | "OPM Muna!" (26 Semibold), "How is Filipino music doing on the chart?", right block "Data as of ..." / "Chart runs ~2 days late" (same sheet as Page 1) |
| Market line | 28 | Same sheet as Page 1 |
| Body | 628 (4.9a-3, fills 784 like Page 1) | Left 734: card "Verified OPM share of streams by day, % (axis from 55%)" (the green share line, moved from Page 1). Right 450, two cards of 314: "Where OPM sits on the chart" and "Fastest-growing verified OPM (streams, 7 days)" |
| Legend | 24 | "■ Verified OPM" green; "Verified = Filipino artist or Tagalog lyrics, confirmed" |
| Footer | 40 | Same two lines as Page 1 |

- "Where OPM sits on the chart": three rows ordered by `Bucket Order` (sorted descending on the calc `Bucket sort` = 0 - Bucket Order), green bar = `Verified Share`, axis fixed 0 to 1 so bars compare. The row header is one text calc `Depth label`: "Top 10  ·  8 of 10  ·  71% of streams" (header width 270, left-aligned).
- "Fastest-growing verified OPM": five rows, row header `Grow Label`, green bar = `Grow Pct` (axis max 3x the longest bar, room for the label), bar label `Grow Text`. The placeholder row ("No verified growers this week", 0) shows like Climbers.
- Not built: a New-verified-entries card (`v_verified_new` stays unused).
- The "Market line" and "Chart date" sheets sit on both dashboards.

# Page 3 "Breakouts" (4.9b-2, 2026-12-19)

Third dashboard, 1200 x 800, same theme, fonts, padding and fixed sizes. Data: tabs `v_breakout_top` (8 rows, top by growth score of the latest flag week) and `v_leadlag_status` (1 row).

| Zone | Height | Content |
|---|---|---|
| Header | 64 | "Breakout Watch" (26 Semibold), "Which songs are taking off this week?", right block "Week of Nov 30" / "Weekly flags, updated Wednesdays" (sheet `Flag week`, from `Flag Week`) |
| Slim line | 28 | "23 songs flagged this week  ·  top 8 by growth score" (sheet `Flags line`, from `Flags Total`) |
| Body | 628 | Left 734: card "Flagged this week (bar = growth score)" (sheet `Flagged list`): row header `Flag Label`, bar `Flag Bar` coloured by `Flag Status` (green Verified, gray Other), label `Flag Text`, header width 300, placeholder row handled. Right 450, two cards of 314: static text "Do flags hold up? Still charting after 14 days" and "Does YouTube lead Spotify?" (sheet `Lead lag`: `Leadlag Text` big, static caption) |
| Legend | 24 | Verified OPM, Not verified, "growth score = how far this week's streams jump above normal" |
| Footer | 40 | Two lines: source and "not predictions"; Verified OPM and growth score definition |

- Relationships: cwtwb refuses tables that are not linked, so every table joins `v_overview_daily` on a date. No sheet uses two tables from different relationships, so Tableau never joins them in a view. `Flag Week` is a weekly date, so it rarely matches a chart date (placeholder-grade link).

**Data model for the Tableau swap** (recreate by hand on the Google Sheet; every join is Date = date, relationship not join, in Tableau's names)

| Table (Sheet tab) | Key field | Joins to |
|---|---|---|
| `v_overview_daily` | `Date` | root, the other twelve tables join to it |
| `v_opm_share` | `Date (V!Opm!Share)` | `v_overview_daily` . `Date` |
| `v_climbers` | `Chart Date` | `v_overview_daily` . `Date` |
| `v_new_songs` | `Chart Date (V!New!Songs)` | `v_overview_daily` . `Date` |
| `v_opm_depth` | `Chart Date (V!Opm!Depth)` | `v_overview_daily` . `Date` |
| `v_verified_growers` | `Chart Date (V!Verified!Growers)` | `v_overview_daily` . `Date` |
| `v_breakout_top` | `Flag Week` | `v_overview_daily` . `Date` |
| `v_leadlag_status` | `Leadlag Asof` | `v_overview_daily` . `Date` |
| `v_artist_tracks` | `Date (V!Artist!Tracks)` | `v_overview_daily` . `Date` |
| `v_top_artists` | `Artist Date` | `v_overview_daily` . `Date` |
| `v_health_summary` | `Health Asof` | `v_overview_daily` . `Date` |
| `v_data_health` | `Run Date` | `v_overview_daily` . `Date` |
| `v_verified_top` | `Vtop Date` | `v_overview_daily` . `Date` |
- The Page 3 dashboard is named "Breakouts", so the flagged list sheet is `Flagged list` (a sheet and a dashboard may not share a name).
- TODO (after Dec 22): `v_breakout_precision` fills; replace the static "Do flags hold up?" text with a bar chart of `still_charting / flagged` by week from that view (add it to `VIEWS`, rebuild).

# Page 4 "Artists" (4.9c, 2026-12-19)

Fourth dashboard, 1200 x 800, same theme, fonts, padding and fixed sizes. Data: `v_top_artists` (10 rows) and `v_artist_tracks` (all artists, one row per track and day).

| Zone | Height | Content |
|---|---|---|
| Header | 64 | "Artist Spotlight" (26 Semibold), "Who is carrying the charts?", right block "Data as of ..." (sheet `Chart date`, shared) |
| Slim line | 28 | Static: "Pick an artist: their streams by day and every song on the chart" |
| Body | 628 | Left 440: card "Top 10 artists by streams today" (sheet `Top artists`: row header `Artist Name` width 130, bar `Artist Streams` coloured by `Artist Status`, label `Artist Text`). Right 744: picker (50), card "Streams by day, M" (290, sheet `Artist by day`: line of `Artist streams M` per `Artist day`), card "Tracks on the chart" (288, sheet `Artist tracks`: row `Track`, bar = peak streams, colour `Artist track status`, label `Artist track text` "best #12  ·  peak 0.8M  ·  9 days") |
| Legend | 24 | Verified OPM, Not verified, definition |
| Footer | 40 | Source and artist-name caveat |

- Naming: `v_artist_tracks` repeats `v_overview_daily`'s column names, so every one of its columns carries ` (V!Artist!Tracks)` (the later Sheet tab gets the suffix; `v_artist_tracks` is after `v_overview_daily`). `caption()` produces it; formulas use the constant `A`.
- Picker: a string parameter `Artist pick` (list = every artist in the data at build time, default = top verified artist of `v_top_artists`, Uncle Dags). Both right sheets filter on the boolean calc `Picked artist` = artist = parameter AND `Source` <> 'backfill'. A parameter applies to every sheet by itself; cwtwb cannot share one quick filter between two sheets. Limit: the list is fixed at build time (new artists appear after a rebuild); the parameter has to be recreated by hand in the Replace Data Source step only if Tableau drops it (it lives in the workbook, not the data source).
- Verified status per artist (left card) is the view's rule: at least half of the artist's streams from verified songs.

- 4.9d touch-ups: `Artist tracks` has a fixed axis 0 to 2x the biggest track of any artist (the picker changes the data, so the max cannot follow the picked artist; small artists get shorter bars); `Artist by day` shows dots on the line (`mark-markers-mode` = all), so a one-day artist still shows.

# Page 5 "Pipeline" (4.9d, 2026-12-19)

Fifth dashboard, 1200 x 800, same theme, fonts, padding and fixed sizes (heights 64 + 28 + 628 + 24 + 40 = 784). Question: "Can I trust this data?". Data: `v_health_summary` (6 rows, last column `health_asof` = latest non-backfill chart date) and `v_data_health` (one row per run).

| Zone | Height | Content |
|---|---|---|
| Header | 64 | "Can I trust this data?" (26 Semibold), "Health of the daily pipeline behind every page", right block "Last run: Dec 18" (sheet `Last run`, `MAX(Run Date)`) over "Chart data runs ~2 days late" |
| Slim line | 28 | "3 of 6 checks OK  ·  3 warnings" (sheet `Health line`, calc from `Health Status`) |
| Body | 628 | Left 600: card "Health checks" (sheet `Health checks`): one row per check ordered by `Health Order` (sort calc `Health sort` = 0 - Health Order), header `Health Check` (width 210), bar = constant `Health bar` = 1 on a fixed 0 to 1 axis, coloured by `Health Status` (ok `#8FA3B8`, warn amber `#F2A93B`), label `Health Text`. Right 584: card "Rows loaded per daily run, last 14 runs (red = failed run)" (sheet `Runs loaded`): bar per run (`Run` = "#" + Run Id), `Rows plot` = ZN(Rows Loaded) so a failed run (NULL rows) shows "0", axis from 0 to 1.15x the biggest of the last 14 runs, filter calc `Recent run` = Run Id > latest - 14; failed `#E4572E`, success `#8FA3B8` |
| Legend | 24 | "■ OK" blue-gray, "■ Warning" amber, "■ Failed run" red |
| Footer | 40 | Source; "Every load is validated before it is stored, writes are upserts (safe to repeat), and Dec 7 was never collected." |

- Colour rule: green is only "verified OPM" on the other pages, so OK is the neutral blue-gray; red only for failed runs.
- Relationships: `Date` = `Health Asof` and `Date` = `Run Date` (no twin name in earlier tables, so no suffix; `Status`, `Job` are also unique). No sheet mixes tables.
- Limits: `Run` is text, fine while run ids stay at 2 digits for the last 14 runs (sort is alphabetical); the run chart shows runs of every job (all `daily` so far).

# Design pass 4.11 (2026-12-20, after the owner's screenshots)

Supersedes the page tables above where they differ. Same canvas, theme, fonts, padding and fixed 1200 x 800 zones. 13 tables now (`v_overview_daily` plus twelve joined on a date).

**Wording rules.** Each page has its own slim line, chart titles and footer; no sentence repeats across pages. "Chart runs ~2 days late" is now "kworb lags 2-3 days" (Page 1 header, Page 5 header). Header right blocks are one sheet per page: `Chart date` (Page 1), `Chart date 2` (Page 2, "Share counts confirmed songs only"), `Chart date 4` (Page 4, "Artists as credited on the chart"). The slim lines are `Trend line` (Page 1) and `Market line` (Page 2), separate sheets.

| Page | Change |
|---|---|
| 1 Trending | Slim line `Trend line text` = "Top 200 streamed 47.6M on the latest day  ·  #1 GDEE  ·  124 of the top 200 are verified OPM" (example from Dec 15; the numbers change daily, on Dec 17 it reads 46.8M, #1 GDEE, 119), all from `v_overview_daily` (latest chart day, no backfill). Page 2's line keeps the share wording, without the song count. |
| 2 OPM Muna | New view `v_verified_top` (columns `vtop_label`, `vtop_streams`, `vtop_text`, `vtop_date`). New sheet `Verified top`: top 10 verified OPM songs of the latest chart day, row "1  track" (track cut at 34, header 300), green bar = streams, label after the bar "artist  ·  PH #2  ·  1.2M" (artist cut at 22, light text, axis 2.6x so it fits). Left column: share card shortened to 230, ranking card 398; right column unchanged (two cards of 314). Footer is its own (share is a minimum; growth definition). |
| 3 Breakouts | Right cards share one structure: title, bold 26 pt status line (48 px), 13 pt caption: "First check Dec 22" and "6 of 7 days collected" (`Leadlag line` = dates of needed). `Lead lag` sheet is the status line only. Row header = track only (calc `Flag track`, cut at 34 characters); the bar label is "artist  ·  ▲ n  ·  #rank  ·  reason" (calc `Flag bar text`, artist cut at 20); axis 3x. |
| 4 Artists | Card "Trending artists today"; label `Artist top text` = "n songs  ·  x.xM" (the cut-off "top: track" is gone), header 150, axis 2.4x. Picker is the parameter with caption "Filter by artist", own 64 px row at the top of the right column. Right card titles are sheets `Artist title 1` / `Artist title 2` ("<artist>: streams by day", "<artist>: tracks on the chart"). `Artist track text` starts with two non-breaking spaces, axis 3x, so the label clears the bar. |
| 5 Pipeline | One column: strip `Health line` ("3 of 6 checks OK, 3 warnings  ·  Last run: ...  ·  Songs: ...  ·  Latest chart ..., n days old"), then card "Health checks": 6 rows of 48 px, a coloured dot (`Circle` mark at 0.02 on a 0 to 1 axis, ok `#8FA3B8`, warn `#F2A93B`) with the check name left (header 260) and the detail text beside the dot. Under it the full-width run chart (282 px). Failed runs plot a fixed bar of 8% of the biggest of the last 14 runs, red `#E4572E`, labelled "failed". `Run` = "#" + id space-padded to 3 characters so text sorts like the number past run 100. |

Limits: the dot size and the picker's white background are Tableau defaults cwtwb cannot set; the dynamic titles and the picker caption need a look in Tableau after Replace Data Source.

# Design pass 4.12 (2026-12-20, owner's second round of screenshots)

Supersedes 4.11 where they differ. No table was dropped (13 tables, same relationships); `v_leadlag_status` and the `Lead lag` sheet stay in the workbook, unused by any dashboard.

| Page | Change |
|---|---|
| 3 Breakouts | The two right cards ("Do flags hold up?", "Does YouTube lead Spotify?") are removed. `Flagged list` fills the full 1184 px width (card inner ~1150 px, header 300, plot ~850). Label = `Flag bar text` (two NBSP, artist cut 20, move, rank, reason; longest ~56 characters, ~430 px at 13 pt) on axis 2.5x the longest bar (~340 px), so bar + label ~770 of ~850 px. `Leadlag line` is capped with MIN, so it can never read "8 of 7". |
| 4 Artists | Picker zone is 52 px (was 64); the two right cards are 288 px each (were 282). Post-build patch in `build()`: the paramctrl zone's `background-color` becomes the card colour `#1C1C1E` and its title run gets `fontcolor` white. The caption comes from the zone's own title (custom-title run "Filter by artist"), there is no second caption. Still a parameter. `Artist tracks` row header = `Artist track short` (track cut at 30, width 230). |
| 5 Pipeline | The dot sits at 0.02; the label is `Health label` = 4 non-breaking spaces + `Health Text`, so the text starts clear of the dot. Failed-run bar is 12% of the biggest recent run (was 8%) so the "failed" label fits on it. |
| 1, 2 | Side panels (`Climbers`, `New songs`, `Growers`): row header = track only (cut at 22, width 170, calcs `Mover track`, `New track`, `Grow track`); label after the bar = two NBSP + artist (cut 12) + short value ("▲ 81", "0.18M", "+45%"); axis 3.5x. `Verified top`: header = `Vtop track` ("n  track" cut at 30, width 260); label `Vtop bar text` = artist (cut 16) + "PH #r  ·  x.xM", axis 3.2x. Tooltips still show the full text where the view has it. |
| All bar sheets | `text-align: left` is removed from every bar sheet's label style (Climbers, New songs, Growers, Verified top (had none), Flagged list, Top artists, Artist tracks, and Health checks), matching Page 1 `Top 10`: it put the label at the bar's left edge, on the bar. Labels now start after the bar end; the estimates in this table already count bar + label. `Health label` is now 4 non-breaking spaces (was 8). Text sheets keep their `text-align` (it aligns the text block, no bar). Every label carries two leading NBSP (`PAD`) so it never starts on the bar. Estimates assume ~7 px per character at 12 pt and ~7.5 at 13 pt; not seen in Tableau. |

# Design pass 4.13 (2026-12-20, after the dashboard critique)

Supersedes 4.11 and 4.12 where they differ. Same theme, fonts, fixed 1200 x 800 zones. Still 13 tables and the same relationships (no table added). Two views changed by appending columns: `v_breakout_top` and `v_artist_tracks`.

**Page order:** 1 Trending, 2 Breakouts, 3 OPM Muna, 4 Artists, 5 Pipeline (dashboard names `Trending`, `Breakouts`, `OPM Muna`, `Artists`, `Pipeline`). No footer or legend names a page number.

**Wording:** the gray state is "Not verified (yet)" in every legend and in the Page 1 share chart. Verified OPM = `opm_label = 'opm'` AND `COALESCE(opm_verified, false)`.

| Page | Change |
|---|---|
| 1 Trending | Header sub: "LSS = last song syndrome, the dashboard's name. What is the Philippines streaming right now?". The one-sentence slim line is replaced by three big numbers (76 px row, 28 pt Semibold, caption 12 pt gray): `KPI streams` (+ `KPI streams cap`) "46.8M" / "top-200 streams today  ·  +x% vs previous day" (v_opm_share); `KPI top` (+ `KPI top cap`) #1 song (cut 22) / "#1 song today  ·  artist"; `KPI verified` "119 / 200" / "songs in the top 200 are verified OPM" (one sheet, fixed caption). Bottom card is now `Share area`: stacked area of each day's streams split verified OPM (green) vs not verified (yet) (gray), calc `Streams share` = day's streams of the group over the day's total (FIXED on `Date`, daily rows only, filter calc `Daily row`), axis fixed 0 to 100%. Climbers label = artist (cut 8) + "▲ 81  ·  now #50" (axis 4.5x). Zones: header 64, KPI 76, body 400 (climbers and new 200 each), area 180, legend 24, footer 40. Sheets `Trend line`, `Total streams` and calcs `Streams daily M`, `End streams label`, `Trend line text` are gone. |
| 2 Breakouts | Two lists on one page: `Verified flags` (card "Verified OPM flags (top 8)", 352 px) and `Flagged list` (card "All flagged songs (top 6)", 276 px), same axis (2.6x the highest score) so bars compare. Both read `v_breakout_top`, filtered on `Flag List` = Verified / All. Row header = `Flag track`: the track alone in curly quotes (cut 32), so a song called "13" reads as “13”, not a rank. Bar = growth score; label `Flag bar text` = artist (cut 20) + "score 2.5  ·  PH #80  ·  ▲ 4  ·  streams surge" (rank is the one on the flag day; "score n/a" when the song has too little history, bar 0). Slim line `Flags line text`: "8 of 23 flagged songs this week are verified OPM". Placeholder row "No verified OPM flags this week". |
| 3 OPM Muna | The share is a big number (`KPI share` "63.7%", 28 pt) with its caption beside it (`KPI share cap`: "of top-200 streams are verified OPM, at least  ·  +x pts vs previous day"); zones: header 64, KPI 56, body 600, legend, footer. `Market line` sheet and calc removed. `OPM depth` label = "Top 10  ·  71%" (one metric per bar, song count dropped, header 170). Card titles: "Where OPM sits: verified share of streams", "Fastest-growing verified OPM, 7 days". |
| 4 Artists | `Artist track text` = "now #14  ·  peak 0.8M" (or "not on the latest chart"); uses the new `v_artist_tracks.track_now_rank` (caption `Track Now Rank`). The "N days" part is gone. Legend text updated. |
| 5 Pipeline | `Runs loaded` x axis is the run's Manila date as a discrete date (calc `Run`, "Dec 18"), sorted by date by Tableau; bars use MAX (not SUM) so two runs on one date never add up. Failed run is still red (`Rows plot` fixed bar, label "failed"). |

**Gaps (Dec 7 was never collected):** `Share by day`, `Share area` and `Artist by day` now use a discrete exact-date axis (`Day`, `Chart day`, `Artist day`, shown "Dec 7") with Tableau's "show missing values" on (`show-full-range`), so Dec 7 is an empty column and the line breaks there. The runs chart has no Dec 7 column (its x axis is runs, and no run happened that day); the Pipeline warning strip carries that. Not verified in Tableau.

**Views changed (append columns only):**
| View | Appended | Why |
|---|---|---|
| `v_breakout_top` | `flag_list` ('Verified' / 'All'), `flags_verified` | two lists in one table; the verified count for the slim line. Rows: top 8 verified + top 6 all (14 rows) instead of top 8. `flag_bar` is the score floored at 0 (NULL = 0), `flag_text` now starts with "score x.x". `flag_week` stays the first column (existing key). |
| `v_artist_tracks` | `track_now_rank` | the track's rank on the latest non-backfill chart date, NULL when off the chart |

**Calc captions added:** Streams caption, Top song, Top song caption, Verified count text, Share caption, Daily streams, Streams share, Share status, Daily row, Chart day. Changed: Day, Artist day, Run (now dates), Depth label, Flag track, Flag bar text, Flags line text, Mover bar text, Artist track text. Removed: Market line text, Trend line text, Streams daily M, End streams label.

**Sheets:** new `KPI streams`, `KPI streams cap`, `KPI top`, `KPI top cap`, `KPI verified`, `KPI share`, `KPI share cap`, `Share area`, `Verified flags`. Removed `Trend line`, `Market line`, `Total streams`. 13 tables unchanged. For the Replace Data Source step: new Sheet columns `Flag List`, `Flags Verified`, `Track Now Rank` (the Sheet tabs are re-exported; no new tab).

# Design pass 4.14 (2026-12-20, owner-approved critique fixes)

Supersedes 4.11 to 4.13 where they differ. Same 13 tables, relationships and fixed 1200 x 800 zones. No view changed.

| Item | Change |
|---|---|
| Tooltips | Every chart sheet has a rich tooltip (`tip(ed, sheet, head_field, (label, field), ...)`, cwtwb `configure_custom_tooltip`): bold track/artist/run, then rank, streams, 7-day change (Top 10), `Mover Text` / `New Text` (side panels), `Flag Text` = score, rank, move, reason (flag lists), songs and top track (Top artists), best rank and streams (Artist by day), run date, rows loaded, status, issues (Runs loaded), result and status (Health checks). Fields come from the sheet's own table only. Not seen in Tableau. |
| Click to filter | Native parameter action `Pick artist` on dashboard `Artists` only: clicking a `Top artists` bar sets parameter `Artist pick` (source field `Artist Name`, keep current value on deselect). Both right-hand cards already filter on the parameter, and the dropdown stays. Text line above the cards says so. Not tested in Tableau. |
| Colour | `Artist by day` line and dots use the "not verified" gray `#9A9AA0` (was steel blue). Steel blue `#8FA3B8` is now only Page 5 "ok" (health dots, success bars, legend "OK"). |
| Contrast | Footers, legend notes, KPI captions, header sub-lines and the range line use `FOOT` `#D6D6D6` (about 10:1 on `#1C1C1E`; was `#B3B3B3` at 11 px). Footers are 12 px, 2 lines each, and no sentence repeats across pages (the "Verified OPM = ..." definition is only in Page 1's footer). |
| Date range | Header right block is two stacked sheets: line 1 the data-as-of (`Chart date`, `Chart date 2`, `Chart date 4`, `Flag week`, `Last run`), line 2 `Range` / `Range kworb` = "Dec 6 to Dec 17" from calcs `First chart day` and `Latest chart day` (v_opm_share), with "  ·  kworb lags 2-3 days" on Pages 1 and 5 only. The old second lines ("Share counts confirmed songs only", "Artists as credited on the chart", "Weekly flags, updated Wednesdays") are gone (the footers say the same). |
| Breakouts wording | Sub-line "Which songs took off in the latest flag week?", `Flag week text` "Latest flag week: Nov 30", `Flags line text` "... flagged songs in the latest flag week are verified OPM". Footer says once that streams-surge flags always score above rank-climb flags (surge needs score > 2.0), so surges list first. The placeholder row text "No verified OPM flags this week" comes from the view (not changed). |
| Climbers | Axis 5.5x the largest bar (was 4.5x) so the longest label ("Coming ...  ·  ▲ 65  ·  now #112", ~31 chars, ~215 px) fits the ~255 px plot beside the shortest tall bar. |
| Pipeline `Run` | `DATE(DATEADD('hour', 8, [Started At]))`: two runs on one date land in the same column (bar height = MAX). |

**Colour values (contrast on the card `#1C1C1E`):** not verified (yet) gray `#9A9AA0` 6.1:1 (was `#5A5A5E`, 2.5:1, raised everywhere it is used: bars, area, line, legend squares, so one gray means "not verified (yet)"); verified green `#1ED760` 8.9:1; Page 5 ok `#8FA3B8` 6.6:1.

# Design pass 4.15 (2026-12-20, owner screenshot after the data-source swap)

| Item | Change |
|---|---|
| `Share area` empty | Now a Bar mark (was Area) on the same discrete `Chart day` axis, show-full-range kept (Dec 7 = empty column), stacked per day, axis fixed 0 to 100%, green verified / gray `#9A9AA0` not verified (yet), same tooltip. Sheet name and card title unchanged. Cause of the empty Area is not certain (Area on a discrete axis, or the `Streams share` calc returning null); bars on a discrete axis are the safe mark. |
| `Streams share` | Kept: `SUM([Daily streams]) / MIN({FIXED [Date] : SUM([Daily streams])})`. `Source`, `Opm Label`, `Opm Verified`, `Streams` and `Date` all come from `v_overview_daily`, one table, so the relationships model does not split the calc. FIXED on `Date` ignores `Share status` in the view, so the two groups sum to 100% per day. A `TOTAL()` table calc was rejected: its default addressing runs across days and needs a manual compute-by in Tableau. Backfill rows give a null `Daily streams`, so those days stay empty. |
| Header sub-line | "LSS = last song syndrome. What is the Philippines streaming right now?" (was cut at the right edge). |
| Climbers / New songs | Track cut 20 chars (was 22; no word-boundary cut), row header 180 px (was 165), Climbers label has 4 non-breaking spaces before the artist, axis 6x (was 5.5x); longest label (~31 chars, ~210 px) fits the ~238 px plot. |
| Line charts | `Share by day` and `Artist by day`: Line on a discrete date axis does draw a line in Tableau, breaking at the empty Dec 7 column. `Share by day` now has markers on (as `Artist by day` already did) so it shows dots if the line fails. Not converted to a continuous axis. Not verified in Tableau. |
