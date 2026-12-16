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

**Type:** Roboto if available (Tableau Public Mac may substitute; list what it substituted). Title 24 px medium, left-aligned. Question line 14 px secondary. KPI number 40 px medium, label 12 px secondary above it. Table 12 px. Notes 11 px secondary.

**Layout, top to bottom**
1. Header: "Trending" (left) and "What is the Philippines streaming right now?" under it. At the right, the as-of line: "Chart date Dec 14, 2026" (from the data, not typed).
2. KPI row, three equal blocks separated by 1 px line dividers, no sheet titles, one label each:
   - "Verified OPM share of streams, at least": **65.2%** in teal, small line "+0.8 pts vs previous day".
   - "Total streams": **48.6M** in ink, "+2.1% vs previous day".
   - "Verified OPM songs in the top 200": **125** in ink, "+3 vs previous day".
3. Two columns below, same height:
   - Left (about 60%): "Top 10 songs on the chart" table: Rank, Track, Artist, Streams (right-aligned, full numbers), OPM status shown as the word "Verified" in teal or blank. Light row lines only, no header fill. The two 7-day columns are left out until the data has them (about Dec 16 onward); keep them in the data source.
   - Right (about 40%): "Verified OPM share of streams, by day" as a line with end-of-line label ("65.2%"), y axis zoomed to 55% to 75% and the chart title says "axis starts at 55%". Dec 7 gap shown as a gap (line break), not a joined line. Replaces the stacked area.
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
| Other | `#5A5A5E` | Non-verified bars and everything else |
| Failed (page 5) | `#FF5A5F` | Failures only |

## Layout (1200 x 800, no scrolling, 24 px padding, 16 px gaps, every card same inner padding 16)

1. Header band (no card): "Trending" 28 px white, question line 14 px secondary, chart date right-aligned secondary.
2. KPI row: 3 cards. Label 12 px secondary, number 44 px white (share in accent green), "vs previous day" line 12 px secondary with +/- sign.
3. Main row (same height):
   - Left card, 60%: **"Top 10 on the Philippines chart"** as a horizontal bar chart, NOT a text table. Rows = "Track  ·  Artist" in full (give the label column enough width, wrap or shorten only with a trailing ellipsis as a last resort, never cut the artist), bars = streams, bar colour = Verified OPM (green) vs Other (grey), data label at bar end with streams in millions (1.6M), rank number as a prefix ("1  Alice · GDEE"). Sort by rank. This replaces the truncated table and fills the card.
   - Right column, 40%, two stacked cards:
     a. **"Verified OPM share of streams, by day"**: green line on card, zoomed axis 55% to 75% with the zoom stated in the title, end label (65.2%), gap on Dec 7.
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
