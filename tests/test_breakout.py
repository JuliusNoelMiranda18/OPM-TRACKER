from datetime import date, timedelta

import pandas as pd

from src.breakout import flag_breakouts

JUDGED = date(2026, 1, 31)


def chart_rows(track_key, rank, rank_change, growths):
    """One row per day ending on JUDGED; the last growth value is the judged day's."""
    return [{"date": JUDGED - timedelta(days=len(growths) - 1 - i), "track_key": track_key,
             "track": f"t{track_key}", "artist": "A", "rank": rank, "opm_label": "opm", "opm_verified": True,
             "rank_change_7d": rank_change, "stream_growth_7d": g} for i, g in enumerate(growths)]


def video_rows(track_key, daily_views):
    """Cumulative view counts built from daily views, ending on JUDGED."""
    total, rows = 0, []
    for i, views in enumerate(daily_views):
        total += views
        rows.append({"date": JUDGED - timedelta(days=len(daily_views) - 1 - i),
                     "track_key": track_key, "views": total})
    return rows


def test_breakout_flags_spike_not_steady():
    baseline = [0.01, 0.03] * 10
    chart = pd.DataFrame(chart_rows(1, 1, 5, baseline + [0.50]) + chart_rows(2, 2, 5, baseline + [0.02]))
    videos = pd.DataFrame(columns=["date", "track_key", "views"])
    _, flags = flag_breakouts(chart, videos)

    assert [(f["track_key"], f["reason"]) for f in flags] == [(1, "growth_z")]


def test_breakout_requires_youtube_rise():
    # both climb 30 places; only song 1's daily views go up
    chart = pd.DataFrame(chart_rows(1, 1, 30, [0.0]) + chart_rows(2, 2, 30, [0.0]))
    videos = pd.DataFrame(video_rows(1, [100] * 4 + [200] * 4) + video_rows(2, [100] * 8))
    info, flags = flag_breakouts(chart, videos)

    assert info["yt_check_applied"] is True
    assert [f["track_key"] for f in flags] == [1]
