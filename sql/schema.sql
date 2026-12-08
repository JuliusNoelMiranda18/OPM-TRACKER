-- OPM Breakout Tracker schema (Postgres 17). Safe to re-run.

-- One row per calendar day (Manila): chart dates and YouTube collection dates.
CREATE TABLE IF NOT EXISTS dim_date (
    date_key    int PRIMARY KEY,  -- YYYYMMDD
    date        date NOT NULL UNIQUE,
    day_of_week smallint NOT NULL,
    week_start  date NOT NULL,
    month       smallint NOT NULL,
    year        smallint NOT NULL,
    is_weekend  boolean NOT NULL
);

-- One row per artist; is_opm cached so MusicBrainz is asked once.
CREATE TABLE IF NOT EXISTS dim_artist (
    artist_key     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    artist_name    text NOT NULL UNIQUE,
    is_opm         boolean,
    opm_source     text NOT NULL DEFAULT 'unknown' CHECK (opm_source IN ('override','musicbrainz','unknown')),
    musicbrainz_id text
);

-- One row per Spotify track; caches the YouTube video id.
CREATE TABLE IF NOT EXISTS dim_track (
    track_key        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    spotify_id       text NOT NULL UNIQUE,
    track_name       text NOT NULL,
    artist_key       bigint NOT NULL REFERENCES dim_artist (artist_key),
    youtube_video_id text,
    first_seen       date
);

-- OPM is decided per song (Filipino artist OR Tagalog lyrics). ALTER so existing tables get the columns.
ALTER TABLE dim_track ADD COLUMN IF NOT EXISTS language   text CHECK (language IN ('tagalog','other','unsure'));
ALTER TABLE dim_track ADD COLUMN IF NOT EXISTS opm_label  text NOT NULL DEFAULT 'unknown' CHECK (opm_label IN ('opm','not_opm','unknown'));
ALTER TABLE dim_track ADD COLUMN IF NOT EXISTS opm_reason text CHECK (opm_reason IN ('artist','language','both','override'));
ALTER TABLE dim_track ADD COLUMN IF NOT EXISTS opm_verified boolean;  -- opm backed by a confirmed fact, not only Groq

-- One track on one day's PH Spotify chart.
CREATE TABLE IF NOT EXISTS fact_chart_daily (
    date_key      int    NOT NULL REFERENCES dim_date (date_key),
    track_key     bigint NOT NULL REFERENCES dim_track (track_key),
    rank          int    NOT NULL,
    streams       bigint,
    days_on_chart int,
    source        text   NOT NULL CHECK (source IN ('daily','backfill')),
    PRIMARY KEY (date_key, track_key)
);

-- One track's YouTube video on one day (cumulative totals); date_key is the Manila date they were collected.
CREATE TABLE IF NOT EXISTS fact_video_daily (
    date_key  int    NOT NULL REFERENCES dim_date (date_key),
    track_key bigint NOT NULL REFERENCES dim_track (track_key),
    views     bigint,
    likes     bigint,
    comments  bigint,
    PRIMARY KEY (date_key, track_key)
);

-- One row per pipeline run.
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job           text NOT NULL CHECK (job IN ('daily','weekly')),
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    status        text NOT NULL DEFAULT 'running' CHECK (status IN ('running','success','failed')),
    rows_loaded   int,
    error_message text
);

-- One row per data-quality issue found in a run.
CREATE TABLE IF NOT EXISTS dq_log (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id        bigint NOT NULL REFERENCES pipeline_runs (run_id),
    check_name    text NOT NULL,
    table_name    text,
    rows_affected int,
    severity      text NOT NULL CHECK (severity IN ('info','warn','error')),
    action        text NOT NULL CHECK (action IN ('dropped','flagged','kept')),
    detail        text
);

-- One breakout track per week.
CREATE TABLE IF NOT EXISTS breakouts (
    week_start        date   NOT NULL,
    track_key         bigint NOT NULL REFERENCES dim_track (track_key),
    reason            text   NOT NULL CHECK (reason IN ('growth_z','rank_climb')),
    growth_z          double precision,
    rank_change_7d    int,
    yt_views_change_7d bigint,
    yt_check_applied  boolean NOT NULL DEFAULT false,
    baseline_days     smallint CHECK (baseline_days IN (21,28)),
    judged_date       date,  -- chart date the flag was judged on
    PRIMARY KEY (week_start, track_key)
);
ALTER TABLE breakouts ADD COLUMN IF NOT EXISTS judged_date date;

-- One stored LLM recap per generation.
CREATE TABLE IF NOT EXISTS ai_recaps (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    week_start        date NOT NULL,
    model             text NOT NULL,
    prompt_tokens     int,
    completion_tokens int,
    output_json       jsonb NOT NULL,
    posted            boolean NOT NULL DEFAULT false
);

-- One checked claim (from a recap or an eval question); wrong rows are the hallucination log.
CREATE TABLE IF NOT EXISTS eval_results (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recap_id    bigint REFERENCES ai_recaps (id),
    question_id text,
    claim       text,
    expected    text,
    actual      text,
    correct     boolean NOT NULL
);

-- RLS on, no policies: blocks Supabase REST (anon/authenticated); the postgres owner connection bypasses it.
ALTER TABLE dim_date          ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_artist        ENABLE ROW LEVEL SECURITY;
ALTER TABLE dim_track         ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_chart_daily  ENABLE ROW LEVEL SECURITY;
ALTER TABLE fact_video_daily  ENABLE ROW LEVEL SECURITY;
ALTER TABLE pipeline_runs     ENABLE ROW LEVEL SECURITY;
ALTER TABLE dq_log            ENABLE ROW LEVEL SECURITY;
ALTER TABLE breakouts         ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_recaps         ENABLE ROW LEVEL SECURITY;
ALTER TABLE eval_results      ENABLE ROW LEVEL SECURITY;
