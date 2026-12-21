# Limitations

What this project does not do, or does not yet prove. Facts as of 2026-12-21.

## Data

- **Source lag and scraping.** The chart comes from kworb, a third-party site that scrapes Spotify. It lags 2-3 days, so rankings are always a few days old. If kworb changes its page or blocks the scraper, the daily run fails.
- **Verified share is a minimum.** A song counts as verified only when a Filipino artist or Tagalog lyrics is confirmed by hand. Unconfirmed songs count as not verified, so the 63.4% verified share (Dec 18) understates real OPM. A Groq label alone never verifies.
- **Dec 7 is missing.** It was never collected and is not invented. It shows as a warning in `dq_log` and as a gap (bridged line) on the charts.
- **Backfill vs live.** 5,162 of 7,562 chart rows were backfilled from Nov 6; live collection began Dec 6. Backfilled days have no YouTube data and are left out of "latest" views.
- **Small history.** About six weeks of chart data. Growth z-scores use a 21-28 day baseline, so they are rough.
- **YouTube views are dated by collection day.** Totals are filed under the day they were counted, not the chart date. Songs without a matched YouTube video (5 of 200 on the latest run) have no YouTube figures.
- **Lead/lag between YouTube and Spotify** is not reported: there is too little data for the check to run.

## Breakouts and recap

- **Breakout flags are not predictions.** They mark songs whose streams or rank jumped this week. Whether flagged songs keep charting (precision after 14 days) can first be measured after Dec 22. No impact number is claimed.
- **The weekly job has not posted live.** It was tested with a dry run (Dec 14-20: 11 breakouts, 6 verified OPM) and mocked tests. The Discord webhook was tested with a plain message on 2026-12-21, but a full weekly post has not been seen yet (first scheduled run Wed Dec 23).
- **The recap eval is a small sample.** The 15-question eval scored 15/15 on one flag week (Nov 30, hand-written flags), so it is not a general accuracy rate. The 100% figure for the Dec 14-20 dry run covers only the figures in that one recap.
- **The recap can be generic.** The number check confirms every figure matches the database. It does not judge whether a song fits an OPM recap or whether the wording is good.

## Dashboard and operations

- **Tableau Public does not refresh by itself.** The Google Sheet updates daily, but the owner must republish the workbook to update the public dashboard.
- **OPM labels need people.** Some overrides came from web research and third-party lyric pages. Same-name artists can be mismatched by MusicBrainz.
- **Schedules can pause.** GitHub disables scheduled workflows in a public repo after 60 days without activity, and may start runs late.
