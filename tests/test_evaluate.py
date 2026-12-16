from src.evaluate import check_figures

TRUTH = {"tracks": {"Song A": {"rank": 3, "rank_change_7d": 5, "stream_growth_7d": 12.5,
                               "streams": 100000, "growth_z": 2.1}},
         "market": {"total_streams": 5000000, "verified_opm_share": 8.0}, "artists": ["Artist A"]}


def test_eval_catches_wrong_figure():
    output = {"cited_figures": [{"track": "Song A", "metric": "rank", "value": 3},
                                {"track": "Song A", "metric": "streams", "value": 250000}]}
    right, wrong = check_figures(output, TRUTH)
    assert right["correct"] and right["kind"] == "ok"
    assert not wrong["correct"] and wrong["kind"] == "wrong number"
