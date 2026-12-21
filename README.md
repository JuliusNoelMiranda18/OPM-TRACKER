# OPM Breakout Tracker

A daily data pipeline that tracks the Philippine Spotify chart, finds Original Pilipino Music (OPM) songs that are breaking out, and shows them on a public dashboard and a weekly Discord recap.

## The problem

A record label's marketing and A&R team asks two questions every week: which OPM songs and artists are breaking out, and where should promotion go next week? The PH Spotify chart answers part of this, but it mixes OPM with foreign songs, has no history, and says nothing about growth.

## Result

**[Open the Tableau Public dashboard](https://public.tableau.com/app/profile/julius.noel.miranda/viz/opm-tracker/Trending)** (5 pages)

| | |
|---|---|
| ![Trending](dashboards/1-trending.png) | ![Breakouts](dashboards/2-breakouts.png) |
| ![OPM Muna](dashboards/3-opm-muna.png) | ![Artists](dashboards/4-artists.png) |
| ![Pipeline](dashboards/5-pipeline.png) | |

The main view is what is trending in the Philippines (all chart songs). A separate section ranks **verified** OPM songs: a Filipino artist or Tagalog lyrics, confirmed by hand. An AI label alone never verifies a song.

Breakout precision (do flagged songs still chart 14 days later) is measured from Dec 22 on the Breakouts page once data exists.

## How it works

![Data flow](docs/data_flow.svg)

1. **Daily** (GitHub Actions, 13:00 UTC): collect the PH Spotify chart from kworb (200 songs) and YouTube stats, run 6 validation checks, upsert into Supabase Postgres, export 17 views to a Google Sheet that feeds Tableau.
2. **Weekly** (GitHub Actions, Wednesday 01:30 UTC): flag breakouts (growth z-score above 2.0, or a rank climb of 20 or more), have Groq write a recap from pre-computed numbers only, check every figure in the recap against the database, then post to Discord. A week is never posted twice. The Discord webhook was tested with a message on 2026-12-21; the first scheduled weekly post is Wed Dec 23.

Full diagram: [docs/data_flow.svg](docs/data_flow.svg)

## Key numbers (as of 2026-12-21)

| Item | Value |
|---|---|
| Chart rows | 7,562 (5,162 backfilled from Nov 6; 2,400 collected live since Dec 6) |
| YouTube video-day rows | 2,755 |
| Tracks / labelled OPM / verified OPM | 268 / 184 / 152 |
| Verified OPM share of top-200 streams, Dec 18 | 63.4% (a minimum: unconfirmed songs count as not verified) |
| YouTube coverage, latest run | 195 of 200 songs |
| Daily pipeline runs | 24 recorded: 23 success, 1 failed (early YouTube search 429, since fixed) |
| GitHub Actions daily workflow | green on all 16 runs, about 1 minute each |
| Data quality log | 1 warning (Dec 7 never collected), 20 info (songs without a YouTube video) |
| Weekly dry run, Dec 14-20 | 11 breakouts (6 verified OPM); recap figures 100% matched the database |
| Recap question eval | 15 of 15 questions answered correctly from pre-computed numbers (one flag week, Nov 30; small sample) |
| Tests | 8 pytest tests, all pass |

## Stack

Python, requests, BeautifulSoup, pandas, psycopg, Supabase Postgres, YouTube Data API, Groq, Google Sheets, Tableau Public, Discord webhook, GitHub Actions.

## How to run

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in your own values; never commit .env
python -m src.daily         # collect, validate, load, export
python -m src.weekly --dry-run   # breakouts and recap, nothing posted
pytest -q
```

All secrets come from `.env` (local) or GitHub Actions secrets. `.env.example` lists the names only.

## The 8 tests

| Test | What it protects |
|---|---|
| `test_parse_kworb_daily` | kworb page is parsed into the right rows |
| `test_checks_flag_duplicates_and_rank_gaps` | duplicates and rank gaps are caught |
| `test_checks_flag_impossible_and_spike` | impossible values and 10x stream spikes are caught |
| `test_youtube_stats_batches` | YouTube stats are requested in batches |
| `test_breakout_flags_spike_not_steady` | a spike is flagged, a steady song is not |
| `test_breakout_requires_youtube_rise` | the YouTube check is applied to breakouts |
| `test_eval_catches_wrong_figure` | a wrong number in a recap is detected |
| `test_recap_withheld_when_eval_fails` | a recap that fails the check is not posted |

## More

- [Data dictionary](docs/data_dictionary.md)
- [Limitations](docs/limitations.md)
