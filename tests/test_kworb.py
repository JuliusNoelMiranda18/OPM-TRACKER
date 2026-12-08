from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from src import kworb

FIXTURE = Path(__file__).parent / "fixtures" / "kworb_ph_daily.html"


def test_parse_kworb_daily():
    page = Mock(text=FIXTURE.read_text(encoding="utf-8"))
    with patch.object(kworb.requests, "get", return_value=page):
        rows = kworb.fetch_daily_chart()

    day = date(2026, 12, 4)
    assert rows == [
        {"date": day, "rank": 1, "track": "First Song", "artist": "Artist One",
         "spotify_id": "track111", "streams": 184852, "days_on_chart": 30},
        {"date": day, "rank": 2, "track": "Second Song - Remix", "artist": "ADÉLA",
         "spotify_id": "track222", "streams": 90001, "days_on_chart": 5},
    ]
