from datetime import date

from src.checks import check_rows


def row(day, song, rank, streams):
    return {"date": day, "spotify_id": song, "artist": "A", "track": song, "rank": rank, "streams": streams}


def test_checks_flag_duplicates_and_rank_gaps():
    # "a" appears twice (worse rank listed first); rank 2 is absent
    rows = [row("2026-01-01", "a", 3, 80), row("2026-01-01", "a", 1, 100), row("2026-01-01", "b", 4, 50)]
    clean, issues = check_rows(rows)
    found = {i["check_name"]: i for i in issues}

    assert list(zip(clean["spotify_id"], clean["rank"])) == [("a", 1), ("b", 4)]
    assert found["duplicate_track"]["action"] == "dropped"
    assert found["duplicate_track"]["rows_affected"] == 1
    assert found["rank_gap"]["action"] == "flagged"
    assert "ranks 2, 5," in found["rank_gap"]["detail"]


def test_checks_flag_impossible_and_spike():
    previous = [row("2026-01-01", "spike", 1, 100), row("2026-01-01", "under", 2, 100)]
    rows = [row("2026-01-02", "spike", 1, 1000), row("2026-01-02", "under", 2, 999),
            row("2026-01-02", "zero", 3, 0), row("2026-01-02", "outside", 201, 50)]
    clean, issues = check_rows(rows, previous)
    found = {i["check_name"]: i for i in issues}

    assert list(clean["spotify_id"]) == ["spike", "under"]
    assert clean["date"].tolist() == [date(2026, 1, 2)] * 2
    assert found["impossible_value"]["action"] == "dropped"
    assert found["impossible_value"]["rows_affected"] == 2
    assert found["stream_spike"]["action"] == "flagged"
    assert found["stream_spike"]["rows_affected"] == 1
    assert "spike" in found["stream_spike"]["detail"]
