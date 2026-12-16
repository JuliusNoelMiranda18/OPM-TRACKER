from datetime import date

from src.weekly import build_message

FLAG = {"rank": 1, "track": "Song A", "artist": "Artist A", "verified_opm": True,
        "reason": "growth_z", "growth": 0.5, "rank_change_7d": 5}
RECAP = {"summary_trending": "Unique trending sentence zzz.", "summary_opm": "Unique opm sentence.",
         "recommendations": ["Do a thing."]}


def test_recap_withheld_when_eval_fails():
    ev = {"accuracy": 0.5, "total": 4, "wrong": [{}, {}], "passed": False, "note": ""}
    text = build_message(date(2026, 11, 30), None, [FLAG], RECAP, ev, None)
    assert "Unique trending sentence zzz." not in text
    assert "Recap withheld" in text
    assert "Song A" in text
