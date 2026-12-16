# Dashboard redesign plan (design reference; build moved to Tableau on 2026-12-16, see tableau-plan.md)

Version 2, 2026-12-14. Replaces version 1, which looked AI-made and used things Data Studio can't build.

Mockups of all five pages: [dashboard-mockups.html](dashboard-mockups.html). Every value in them comes from the Dec 12 report screenshots. Where a screenshot doesn't show a value, the mockup shows a grey outline instead of a made-up number.

---

## 1. Who it's for and what they need

| Reader | Problem | What the report must do |
|---|---|---|
| Recruiter or hiring analyst, arriving from the README | Has under a minute and no context | Page 1 says in one line what this is and shows the one number worth remembering: verified OPM is at least 65% of PH chart streams |
| Interviewer who clicks around | Wants to know if the numbers can be trusted | Each page answers one question, labels say exactly what's counted, and the caveats are on the page |
| You, in the demo | Need to show it's a working pipeline | Page 5 shows every run, including the failed one |

---

## 2. Rules for this report

### Data Studio limits (the plan stays inside these)

- **Fixed canvas:** pages don't reflow. Use one size on all pages: 1280 × 960 (page 1 may be 1280 × 1180).
- **Fonts come from the theme menu.** Only Lato, Roboto and Open Sans display numbers well in tables, so the whole report uses **Roboto**, one family. Style comes from size and weight, not from a second font.
- **Available building blocks:** scorecard, table (heatmap or bar per column), time series, column/bar, stacked area, scatter, text, line, rectangle, image, drop-down, date range control, page navigation.
- **Reference lines** work on time series, bar, area and scatter charts. **Reverse Y-axis** is available on time series and area charts.
- **A scorecard shows a number, not a song name.** "Top song" boxes must be a one-row table, or left out.
- **No custom number formats** like `▲0;▼0`. Direction is shown by the sign (+7 / −3) and conditional formatting.

### What makes it look AI-made, and the rule for each

| Tell | Rule here |
|---|---|
| Every chart in its own bordered card | No card borders or backgrounds. Group with spacing and thin divider lines (Data Studio line shapes). |
| A coloured stripe on the headline card, glows, gradients | None. Area fills are flat; Data Studio's default area gradient gets switched off. |
| UPPERCASE LETTER-SPACED LABELS | Sentence case everywhere. |
| Em dashes and filler text ("Unlock insights") | Plain sentences that say what's counted. No dashes as punctuation. |
| Emoji and symbol icons (■ ● ✓) | No icons. Words: "Verified", "Failed". |
| Invented numbers to fill space | A number only if the view returns it. If data is missing, the page says so in words. |
| Four KPIs that all shout | One headline number per page in the accent colour; the rest in black. |
| Green up, red down, blue brand, all at once | Two inks and one accent (below). Direction comes from the sign. |

### Analyst rules (sources at the end)

1. A reader should get the main point in about 5 seconds: one question per page in the title area, and one headline number.
2. Most important number at top left. Order down the page: numbers, then trend, then detail table.
3. At most 8 charts per page.
4. Every number has a comparison or a definition.
5. Bars start at 0. If a line chart's axis is zoomed, say so in its title.
6. State the caveats on the page: Spotify data is about 2 days late, the OPM share is a minimum, and history is thin before about Dec 22.

---

## 3. Design system (Theme and layout → Theme → Customize)

### Colour

| Role | Hex | Use |
|---|---|---|
| Canvas | `#FAFAF8` | Page background (off-white, not pure white) |
| Ink | `#16181B` | Titles, numbers, table text, non-OPM bars |
| Secondary | `#62666B` | Labels, notes, axis text |
| Line | `#E3E3DF` | Divider lines, table row lines, gridlines |
| Light grey | `#C9CAC6` | "Everything else" series, so OPM stands out |
| **Accent** | `#C8341F` | Means one thing: **verified OPM** on pages 1–4, **failed** on page 5. Contrast 5.4:1 on the canvas. |

In the theme, set chart palette colour 1 = Accent, colour 2 = Light grey, colour 3 = Ink, so charts broken down by "OPM status" colour themselves.

### Type (Roboto)

| Element | Size and weight |
|---|---|
| Page title | 34 px, 500 (medium), Ink |
| Question line under the title | 15 px, 400, Secondary |
| Headline number | 52 px, 500, Accent |
| Other scorecard numbers | 34 px, 500, Ink |
| Scorecard labels | 13 px, 400, Secondary, sentence case |
| Section title | 15 px, 500, Ink, with a 1px Line rule 8 px above it |
| Table | 12 px; header 12 px 500 on `#F0F0EC`; numbers right-aligned |
| Notes | 11 px, Secondary |

### Spacing

- 40 px page margin, 24 px between blocks, 48 px between sections.
- Scorecards: no background, no border. A 1px vertical Line between them.
- Tables: no outer border, row lines only, 10 rows per page, row numbers off.
- Charts: no border, gridlines in Line colour, legend at top left.

### Navigation and frame (built once, set as report-level)

- Theme and layout → Navigation → **Tabs**. Page names: `Trending`, `Verified OPM`, `Breakouts`, `Artists`, `Pipeline`.
- Top of each page: title, question line, and at top right a date range control plus the text "Chart date: Dec 12, 2026".
- Bottom of each page, as a report-level text box: "Source: Spotify Philippines daily chart via kworb, about 2 days late. Verified OPM means a Filipino artist or Tagalog lyrics, confirmed by hand. The OPM share is a minimum."

### Data source fixes (do these before any chart)

| Field | Set to |
|---|---|
| `stream_growth_7d`, `verified_opm_share`, `precision` | Type Percent, 1 decimal |
| `streams`, `total_streams`, `rows_loaded` | Number; compact in scorecards (47.5M), full in tables |
| `rank`, `opm_rank`, `rank_change_1d`, `rank_change_7d`, `stream_growth_7d`, `days_on_chart`, `growth_z` | Default aggregation **None** (they're wrong when summed across dates) |
| New calc field `OPM status` (overview, artist sources) | `CASE WHEN opm_label = "opm" AND opm_verified THEN "Verified OPM" ELSE "Other" END` |
| New calc field `Why flagged` (breakouts) | `CASE WHEN reason = "growth_z" THEN "Stream spike" WHEN reason = "rank_climb" THEN "Rank climb" END` |
| Field names | Rename in the data source: `rank_change_7d` → "7-day move", `stream_growth_7d` → "7-day growth", `opm_rank` → "OPM rank", `growth_z` → "Spike (σ)", `issue_summary` → "Checks found" |

---

## 4. Page plans

### Page 1. Trending: "What is the Philippines streaming right now?"

**Sources:** `v_overview_daily` (filter: `source` ≠ backfill), `v_opm_share`.

| Order | Data Studio component | Setup |
|---|---|---|
| 1 | Scorecard (headline) | `verified_opm_share`, latest day. Label "Verified OPM share of streams, at least". Comparison: previous period, shown as change in points. |
| 2 | Scorecard | `total_streams`, compact. Comparison: previous day. |
| 3 | Scorecard | `verified_opm_songs`, label "Verified OPM songs in the top 200" |
| 4 | Scorecard | Record count from `v_breakout_watch`, latest week, label "Breakouts flagged this week" |
| 5 | Stacked area | Date × `streams`, broken down by `OPM status`. Show Stack on, gradient off, Y from 0, Missing data = line breaks. Title: "Daily streams, verified OPM vs everything else". Starts Dec 8 (Dec 6–7 are backfill). |
| 6 | Table | Rank, Track, Artist, OPM status, 7-day move, 7-day growth (heatmap off, text colour by conditional formatting: negative = Secondary), Streams. Sort rank ascending, 10 rows. Conditional formatting: OPM status = Verified OPM → text colour Accent on Track. |
| 7 | Bar chart (horizontal) | Top 10 by `rank_change_7d` on the latest day, coloured by OPM status, data labels on. Title "Biggest climbs this week, in ranks". |

What changed: the constant "Songs on chart: 200" scorecard is removed; the flat 0–100M line becomes the OPM-vs-rest split; the OPM column shows verified status, not the raw label.

### Page 2. Verified OPM: "Which Filipino songs are winning?"

**Sources:** `v_verified_opm` (filters: `source` ≠ backfill; table also `is_latest` = Yes), `v_opm_share`.

| Order | Component | Setup |
|---|---|---|
| 1 | Scorecard (headline) | `verified_opm_share`, "Share of PH chart streams, at least" |
| 2 | Scorecard | `verified_opm_songs`, "Verified songs on the chart" |
| 3 | Scorecard | `verified_opm_streams`, compact, "Verified OPM streams, latest day" |
| 4 | Column chart | Date × `verified_opm_streams`, Accent, Y from 0. Title: "Verified OPM streams per day". (Replaces the 29.4M–31.4M line that made a 1.5% wobble look like a crash.) |
| 5 | Table | OPM rank, Track, Artist, PH rank, Streams, 7-day growth (shown as a **bar** in Accent). Sort OPM rank ascending, 10 rows. |
| 6 | Bar chart | Top 8 verified songs by `stream_growth_7d`, Accent, % labels. Title "Fastest growing verified songs, 7 days". |

### Page 3. Breakouts: "Which songs are taking off this week?"

**Sources:** `v_breakout_watch`, `v_breakout_precision`.

| Order | Component | Setup |
|---|---|---|
| 0 | Drop-down | `week_start`, single select, default latest week, top right |
| 1 | Scorecard (headline) | Record count, label "Songs flagged this week" (replaces "Record Count") |
| 2 | Text box | "Flag accuracy (still on the chart 14 days later): first result about Dec 22, when the first check date's chart arrives." Swap for a scorecard on `precision` once the view has rows. |
| 3 | Scatter chart | X = `rank_change_7d`, Y = `growth_z`, dimension Track, colour by OPM status. **Reference lines:** X = 20 ("climb rule"), Y = 2 ("spike rule"). Title "Each flagged song against the two flag rules". Songs past either line were flagged. |
| 4 | Table | Track, Artist, OPM status, Why flagged, Rank, 7-day move, Spike (σ), YouTube check (`yt_check_applied` as Yes/No). Sort Spike descending. Null σ shows blank, not "null" (Style → Missing data → Show as blank). |
| 5 | Text box | The rule in one sentence: "Flagged when 7-day stream growth is more than 2σ above the song's own 28-day average, or it climbs 20 or more ranks in 7 days. Rising YouTube views are also required once 8 days of view data exist." |

### Page 4. Artists: "How is one artist doing over time?"

**Source:** `v_artist_tracks` (filter: `source` ≠ backfill).

| Order | Component | Setup |
|---|---|---|
| 0 | Drop-down | `artist`, **single select**, search on, default set to one artist. Without a default the page mixes all 249 songs. |
| 1 | Scorecard (headline) | `MIN(rank)`, "Best rank in range" |
| 2 | Scorecard | `COUNT_DISTINCT(track)`, "Songs charted" |
| 3 | Scorecard | `COUNT_DISTINCT(date)`, "Days on the chart" |
| 4 | Time series | Date × streams, breakdown Track (max 5), Missing data = line breaks. Title "Daily streams per song". |
| 5 | Time series | Date × rank, breakdown Track, **Reverse Y-axis on** so #1 is at the top. Title "Chart rank per song". |
| 6 | Table | Track, OPM status, Days charted (`COUNT_DISTINCT(date)`), Best rank (`MIN`), Average daily streams (`AVG`, labelled as average). Sort best rank. Replaces "Record Count" and the unlabelled averages. |

### Page 5. Pipeline: "Can today's numbers be trusted?"

**Source:** `v_data_health`.

| Order | Component | Setup |
|---|---|---|
| 1 | Table, 1 row (headline) | Latest run: Run date, Status, Rows loaded, Issues. Status text in Accent when it is "failed". A one-row table, because a scorecard can't show text. |
| 2 | Scorecard | Record count, "Runs since Dec 6" |
| 3 | Scorecard | Calc `SUM(CASE WHEN status = "success" THEN 1 ELSE 0 END) / COUNT(run_id)`, Percent, "Successful runs" |
| 4 | Stacked column | `run_date` × Record count, breakdown `status`, success = Ink, failed = Accent. Title "Runs per day". |
| 5 | Table | Run date, Job, Status, Rows loaded, Issues, Checks found (full width, wrap text on). Sort run date descending. Remove the Record Count column. |
| 6 | Text box | "info: logged and kept. warn: flagged for review. error: the run stopped. Error messages aren't published because they can contain connection details." |

---

## 5. Work packages for parallel agents

The plan splits into one shared package (WP0) and five page packages (WP1 to WP5). Page packages don't depend on each other, so after WP0 they can run at the same time. Each package is written to be handed to an agent on its own: it names the report page, the data source, and what "done" means.

### How agents share the report

- **One report, one editor per page.** Data Studio saves automatically, so two agents on the same page overwrite each other. Rule: an agent touches only its own page and its own data source. Nothing else.
- **Report-level settings are WP0 only.** Theme, navigation, canvas size, footer text, and the data source fields are edited once, before the page packages start. Page agents must not change them. If a page needs a new field or a style change, the agent writes it under "Requests for WP0" at the end of its package and stops there.
- **Each agent uses its own browser tab or session**, opened on its own page URL (page ids below), and reports in the format: done items, skipped items with the reason, anything blocked.
- **Known constraint: lower canvas clicks fail.** With the built-in browser pane, clicks on the lower part of the canvas are rejected ("could not be attributed to a frame (frame owner is CSS-transformed (scaled))"). Components in the upper area, the side panels, the data source editor and the Resource menu all work. Effects: an agent can't reliably place a new chart or select an existing one low on the page. Workarounds, in order: (1) reload the page and act on the upper area first; (2) build components at the top of the canvas, then move them with the Arrange or Position fields in the Style panel instead of dragging; (3) reduce the viewport height so the whole page sits in the upper area; (4) if still blocked, stop and list the components the owner must select or drop, then configure them from the Setup and Style panels once selected. Don't retry the same click repeatedly, and don't drag-resize (it moves components instead).
- **No visual checking loop.** Per the owner's instruction, agents configure and move on; the owner reviews. Agents do tick the finished-page checklist (section 6) from what they set, not from screenshots.

### Page ids and data sources

| Package | Page (new name) | Page id | Data source (alias) | View |
|---|---|---|---|---|
| WP1 | Trending | `zdCFG` | ds0 (reusable, 6 charts) | `v_overview_daily`, `v_opm_share` |
| WP2 | Verified OPM | `p_vl2y3fe19d` | ds8 | `v_verified_opm` |
| WP3 | Breakouts | `p_v6mrweh69d` | ds14 | `v_breakout_watch`, `v_breakout_precision` |
| WP4 | Artists | `p_pz3nqhh69d` | ds15 | `v_artist_tracks` |
| WP5 | Pipeline | `p_y540djh69d` | ds16 | `v_data_health` |

Editor URL for a page: `https://datastudio.google.com/reporting/aa66708d-f86d-47d7-83c7-caaea2bceea6/page/<page id>/edit`. Data source aliases are as listed in Resource, Manage added data sources; confirm the mapping there before starting, since the aliases follow creation order.

### WP0. Shared setup (one agent, first, blocks everything else)

| Step | Work | Done when |
|---|---|---|
| 0.1 | Data source fixes, section 3 table, all five sources. Status on 2026-12-14: `OPM status` added to ds0 and the artist source; `Why flagged` added to the breakouts source; renames and aggregation None done on the overview, verified OPM and breakouts sources. Still open: Percent type on `stream_growth_7d` (verified OPM source), Number types for `streams`, `total_streams`, `rows_loaded`, `precision` as Percent, `issue_summary` rename to "Checks found", `track_key` aggregation on the artist source, everything on the health source. | Every row of the section 3 table is true in every source that has the field |
| 0.2 | Theme: Roboto, canvas `#FAFAF8`, text Ink, chart palette Accent / Light grey / Ink, gradients off. Replaces the earlier Lato/Lora ivory theme. | Theme matches section 3 |
| 0.3 | Navigation: Tabs. Rename pages Trending, Verified OPM, Breakouts, Artists, Pipeline. | Names and tab bar match section 3 |
| 0.4 | Canvas: every page 1280 × 960 (page 1 may be 1280 × 1180). | Same size on all pages |
| 0.5 | Report-level header and footer: top-right date range control and "Chart date" text, footer source line. | Present on every page |

### Page package template

Each of WP1 to WP5 follows the same shape, so an agent can start from its section alone:

1. **Read first:** section 2 (rules), section 3 (design system), and its own page plan in section 4. Nothing else.
2. **Do:** remove the page's existing components that the plan replaces, then build the components in the plan's order. Everything is set in the Setup and Style panels, using the field names from WP0.
3. **Stay inside:** its own page, its own data source. Report-level items belong to WP0.
4. **Finish with:** the finished-page checklist (section 6) for its page, plus a short report: components built, anything skipped, requests for WP0.

### WP1. Trending (page `zdCFG`)

Build the components in section 4, page 1: four scorecards (headline `verified_opm_share` in Accent), stacked area by OPM status, top 10 table with Accent text on verified tracks, horizontal bar of biggest climbs.
Extra inputs: needs `v_breakout_watch` for the "Breakouts flagged this week" scorecard. Only this page uses it from ds0's report; if that source isn't attached yet, add it as a blended or separate source and note it.
Done when: the page has one Accent number, no "Songs on chart: 200", no raw field names.

### WP2. Verified OPM (page `p_vl2y3fe19d`)

Build section 4, page 2: three scorecards (headline share), column chart of `verified_opm_streams` per day with Y from 0, table with 7-day growth as an Accent bar, top 8 growth bar chart.
Done when: filter `source` ≠ backfill is on, the table is filtered to `is_latest` = Yes, and bars start at 0.

### WP3. Breakouts (page `p_v6mrweh69d`)

Build section 4, page 3: `week_start` drop-down (default latest), headline scorecard, precision text box, scatter with reference lines at X = 20 and Y = 2, flagged table with "Why flagged", rule text box.
Done when: null σ shows blank, the scatter title names the two rules, and the table has no "Record Count" column.

### WP4. Artists (page `p_pz3nqhh69d`)

Build section 4, page 4: single-select artist drop-down with a default artist, three scorecards, daily streams time series, rank time series with Reverse Y-axis on, per-track table.
Done when: the drop-down has a default (otherwise the page mixes 249 songs) and rank axis puts #1 at the top.

### WP5. Pipeline (page `p_y540djh69d`)

Build section 4, page 5: one-row latest-run table (failed status in Accent), runs scorecard, success-rate scorecard, stacked column by status (success Ink, failed Accent), full runs table, notes text box.
Done when: Accent appears only on failed, error messages are not published, and Record Count is gone from the tables.

### Closing package (after WP1 to WP5)

Open the link in a private window; read each page for 5 seconds; check page 1's total streams against SQL (Stage 4 manual check); save screenshots to `dashboards/`. This is the owner's check, with one agent assisting if asked. Then the scribe logs the design decisions and page renames in the vault; the owner commits.

No SQL changes are needed.

## 6. Finished-page checklist

- [ ] No raw field names, no "Record Count", no "null" on any page
- [ ] All growth and share values show as %
- [ ] Each page has one Accent number; Accent means only verified OPM (failed on page 5)
- [ ] No card borders, shadows, gradients or uppercase labels
- [ ] Bars start at 0; zoomed axes say so
- [ ] No Sum on rank, moves, growth or days on chart
- [ ] Caveats visible: 2-day lag, minimum share, thin history
- [ ] Loads in a private window (Unlisted, Viewer)

## Sources

- [Domo: dashboard design best practices](https://www.domo.com/learn/article/dashboard-design-examples-best-practices) (5-second test, top-left priority)
- [Sisense: 4 design principles](https://sisense.com/blog/4-design-principles-creating-better-dashboards) (numbers, then trends, then detail; 5–9 charts)
- [The New Stack: dashboard best practices](https://thenewstack.io/5-dashboard-design-best-practices/) (remove decoration)
- [Google: Looker Studio themes](https://docs.cloud.google.com/looker/docs/studio/themes) (theme font families)
- [Supermetrics community: typography in Looker Studio](https://community.supermetrics.com/data-visualization-32/using-the-right-typography-in-looker-studio-181) (table number fonts)
- [Google: reference lines and bands](https://docs.cloud.google.com/looker/docs/studio/add-reference-lines-and-reference-bands-to-charts)
- [Google: area chart reference](https://support.google.com/looker-studio/answer/7206478) (stacking, reverse Y-axis)
- [Google: scorecard reference](https://docs.cloud.google.com/looker/docs/studio/scorecard-reference)
