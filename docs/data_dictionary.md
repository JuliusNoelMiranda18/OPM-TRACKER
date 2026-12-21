# Data dictionary

Source: `sql/schema.sql` (Supabase Postgres) and `sql/views/*.sql`. Dates are Manila dates. Row-level security is on for every table; only the owner connection reads and writes.

## Tables

### dim_date
One row per calendar day.
| Column | Meaning |
|---|---|
| date_key | Primary key, YYYYMMDD |
| date | The date (unique) |
| day_of_week | Day number |
| week_start | Monday of that week |
| month, year | Calendar month and year |
| is_weekend | True on Saturday and Sunday |

### dim_artist
One row per credited artist string (a collaboration "A, B" is its own row).
| Column | Meaning |
|---|---|
| artist_key | Primary key |
| artist_name | Credited name (unique) |
| is_opm | Cached answer: is this a Filipino artist |
| opm_source | Where that answer came from: `override`, `musicbrainz`, `unknown` |
| musicbrainz_id | MusicBrainz id, if matched |

### dim_track
One row per Spotify track.
| Column | Meaning |
|---|---|
| track_key | Primary key |
| spotify_id | Spotify track id (unique) |
| track_name | Song title |
| artist_key | Link to dim_artist |
| youtube_video_id | Cached YouTube video id (searched once per song) |
| first_seen | First chart date seen |
| language | `tagalog`, `other` or `unsure` |
| opm_label | `opm`, `not_opm` or `unknown`; OPM = Filipino artist or Tagalog lyrics |
| opm_reason | Why: `artist`, `language`, `both` or `override` |
| opm_verified | True when the label rests on a confirmed fact, not only a Groq answer |

### fact_chart_daily
One track on one day's PH Spotify chart. Key: (date_key, track_key).
| Column | Meaning |
|---|---|
| date_key, track_key | Day and track |
| rank | Chart position (1-200) |
| streams | Daily Spotify streams |
| days_on_chart | Days on the chart so far |
| source | `daily` (collected live) or `backfill` (loaded from history) |

### fact_video_daily
One track's YouTube totals on one day. Key: (date_key, track_key). Totals are cumulative.
| Column | Meaning |
|---|---|
| date_key | Manila date the numbers were collected (not the chart date) |
| views, likes, comments | YouTube totals at collection time |

### pipeline_runs
One row per daily or weekly run.
| Column | Meaning |
|---|---|
| run_id | Primary key |
| job | `daily` or `weekly` |
| started_at, finished_at | Run times |
| status | `running`, `success` or `failed` |
| rows_loaded | Rows written |
| error_message | Error text if failed |

### dq_log
One row per data-quality issue found in a run.
| Column | Meaning |
|---|---|
| id, run_id | Row id and the run it belongs to |
| check_name, table_name | Which check, on which table |
| rows_affected | How many rows |
| severity | `info`, `warn` or `error` |
| action | `dropped`, `flagged` or `kept` |
| detail | Free text |

### breakouts
One flagged song per week. Key: (week_start, track_key).
| Column | Meaning |
|---|---|
| week_start | Monday of the judged week |
| track_key | Flagged song |
| reason | `growth_z` (stream growth z-score above 2.0) or `rank_climb` (up 20 or more ranks) |
| growth_z | The z-score |
| rank_change_7d | Ranks climbed over 7 days |
| yt_views_change_7d | YouTube view change over 7 days |
| yt_check_applied | Whether the YouTube condition was used |
| baseline_days | Days of history used for the baseline (21 or 28) |
| judged_date | Chart date the flag was judged on |

### ai_recaps
One stored Groq recap per generation.
| Column | Meaning |
|---|---|
| id, week_start | Row id and week |
| model | Groq model used |
| prompt_tokens, completion_tokens | Token counts |
| output_json | The recap |
| posted | True once sent to Discord |

### eval_results
One checked claim from a recap or an eval question. Wrong rows are the log of wrong figures.
| Column | Meaning |
|---|---|
| id, recap_id | Row id and the recap checked (if any) |
| question_id | Eval question id (if any) |
| claim, expected, actual | What was claimed, the database value, the value found |
| correct | Whether the claim matched |

## Dashboard views (the 17 Google Sheet tabs)

Each view is a read-only query over the tables above, copied daily to a tab that Tableau reads.

| View | Feeds |
|---|---|
| v_overview_daily | Trending: one row per chart date and song, with movement and YouTube views |
| v_opm_share | Verified OPM share of each day's chart streams (a minimum) |
| v_climbers | Trending: top 5 climbers on the latest chart date |
| v_new_songs | Trending: top 5 new songs |
| v_breakout_watch | Breakouts: every flagged song with its figures |
| v_breakout_top | Breakouts: top verified flags and top overall flags of the latest week |
| v_breakout_precision | Breakouts: share of flagged songs still charting 14 days later (empty until Dec 22) |
| v_leadlag_status | Breakouts: how much history exists for the YouTube vs Spotify lead-lag check |
| v_verified_opm | OPM Muna: every verified OPM song per chart date |
| v_verified_top | OPM Muna: top 10 verified OPM songs |
| v_verified_growers | OPM Muna: top 5 verified songs by 7-day stream growth |
| v_verified_new | OPM Muna: top 5 new verified songs |
| v_opm_depth | OPM Muna: verified OPM presence in Top 10, Top 11-50, Top 51-200 |
| v_top_artists | Artists: top 10 artists by streams |
| v_artist_tracks | Artists: one row per artist, track and date (drill-down) |
| v_data_health | Pipeline: one row per run with its data-quality issues |
| v_health_summary | Pipeline: six plain-language health checks |

Helper view `v_chart_movement` (rank and stream change per track per day) sits under most of these and is not exported.
