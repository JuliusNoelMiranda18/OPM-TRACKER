from unittest.mock import Mock, patch

from src import youtube


def fake_get(url, params, **kwargs):
    items = [{"id": v, "statistics": {"viewCount": v[1:]}} for v in params["id"].split(",")]
    return Mock(json=Mock(return_value={"items": items}))


def test_youtube_stats_batches():
    ids = [f"v{n}" for n in range(120)]
    with patch.object(youtube.requests, "get", side_effect=fake_get) as get:
        stats = youtube.fetch_stats(ids)

    assert get.call_count == 3
    assert {v: s["views"] for v, s in stats.items()} == {f"v{n}": n for n in range(120)}
