"""Checks an AI recap against the database (plain code, no LLM) and decides whether it may be posted.

Ground truth is rebuilt from the database (recap.build_payload), never taken from the model output.
Two checks: every cited figure, and every number written in the summaries and recommendations.
Depends on: src.recap (METRICS, build_payload), src.db; tables ai_recaps, eval_results.
Also runs the question eval (eval/questions.json): Groq answers from the payload only, code scores it.
Depends also on: groq, src.config. Used by: weekly (planned).
Run: python -m src.evaluate --week 2026-11-30 --file recap.json [--recap-id N] [--no-save]
     python -m src.evaluate --questions [--limit N] [--no-save] [--sql-only]
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

from groq import Groq

from src import config, db
from src.recap import MAX_TEXT, METRICS, MODELS, build_payload

ACCURACY_MIN = 0.9
# allowed difference per metric (percent metrics are in percent, 1 decimal)
TOL = {"rank": 0, "rank_change_7d": 0, "streams": 0, "total_streams": 0,
       "stream_growth_7d": 0.1, "verified_opm_share": 0.1, "growth_z": 0.01}
NUM = re.compile(r"(#)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(\s*%)?")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
QUESTIONS = Path(__file__).resolve().parent.parent / "eval" / "questions.json"
PAUSE = 8  # seconds between Groq calls: free tier is 8K tokens/min
ANSWER_TOKENS = 300  # small cap; reasoning tokens count too
ASK = ('Answer the question using ONLY the JSON below. "Which song/breakout" means answer with its track name; '
       '"who is the artist" means the artist name; names exactly as written in the JSON; numbers as given '
       '(percent as a plain number). Reply with JSON only: {"answer": number or string}.')
# The same top-10 breakouts the recap model sees (mirrors recap.build_payload); questions' SQL reads it as `top`.
TOP = """SELECT w.track, w.artist, w.rank, w.streams, w.rank_change_7d, round((m.stream_growth_7d * 100)::numeric, 1) AS growth,
       round(w.growth_z::numeric, 2) AS growth_z, coalesce(w.opm_label = 'opm' AND w.opm_verified, false) AS verified
    FROM v_breakout_watch w LEFT JOIN v_chart_movement m ON m.track_key = w.track_key AND m.date = w.judged_date
    WHERE w.week_start = %(w)s ORDER BY w.rank NULLS LAST LIMIT 10"""


def truth(conn, week_start):
    """Rebuild the week's numbers from the database.

    Args: conn; week_start, date. Returns {"tracks": {track name: {metric: value}}, "market": {metric: value}, "artists": [names]},
    taken from recap.build_payload (the same top-10 breakouts the model was shown, so a song outside them
    counts as unknown). Raises RuntimeError if the week has no breakouts.
    """
    p = build_payload(conn, week_start)
    tracks = {b["track"]: {m: b[m] for m in ("rank", "rank_change_7d", "stream_growth_7d", "streams", "growth_z")}
              for group in p["breakouts"].values() for b in group}
    mk = p["market"]
    market = {m: mk[m] for m in ("total_streams", "verified_opm_share")}
    if "previous_verified_opm_share" in mk:  # the model may quote it; only matters for the text check
        market["previous_verified_opm_share"] = mk["previous_verified_opm_share"]
    artists = sorted({b["artist"] for group in p["breakouts"].values() for b in group if b["artist"]})
    return {"tracks": tracks, "market": market, "artists": artists}


def _claim(claim, expected, actual, correct, kind):
    return {"claim": claim, "expected": str(expected), "actual": str(actual), "correct": correct, "kind": kind}


def check_figures(output, truth):
    """Check each of output["cited_figures"] ({track, metric, value}) against truth.

    Returns one claim dict {claim, expected, actual, correct, kind} per figure. kind: "ok", "wrong number",
    "invented song" (track not in the week's data and not 'market'), or "unknown metric". Tolerance per
    metric is in TOL. Pure function, no database.
    """
    claims = []
    for f in output.get("cited_figures") or []:
        track, metric, value = f.get("track"), f.get("metric"), f.get("value")
        label = f"{track} / {metric} = {value}"
        row = truth["market"] if track == "market" else truth["tracks"].get(track)
        if row is None:
            claims.append(_claim(label, "a song in this week's data", track, False, "invented song"))
        elif metric not in METRICS or metric not in row:
            claims.append(_claim(label, f"one of {sorted(row)}", metric, False, "unknown metric"))
        else:
            want = row[metric]
            ok = want is not None and isinstance(value, (int, float)) and abs(value - want) <= TOL[metric] + 1e-9
            claims.append(_claim(label, want, value, ok, "ok" if ok else "wrong number"))
    return claims


def check_text_numbers(output, truth):
    """Check every number written in summary_trending, summary_opm and recommendations.

    Each number must match some number in the week's truth (any song, any metric, same tolerance as that
    metric; the sign is ignored, so "fell 5" matches -5). Song and artist names and ISO dates are removed
    first so digits inside them are not read as figures. To limit false alarms, plain integers 0 to 10 are
    ignored unless marked with '#' or '%'. Returns one claim dict per number (kind "ok" or
    "unsupported number"). Pure function, no database.
    """
    known = [(m, v) for row in [*truth["tracks"].values(), truth["market"]] for m, v in row.items() if v is not None]
    names = sorted([*truth["tracks"], *truth.get("artists", [])], key=len, reverse=True)
    texts = [output.get("summary_trending") or "", output.get("summary_opm") or "", *(output.get("recommendations") or [])]
    claims = []
    for text in texts:
        for n in names:
            text = text.replace(n, " ")
        for hash_, whole, dec, pct in NUM.findall(DATE.sub(" ", text)):
            x = float(whole.replace(",", "") + dec)
            if not (hash_ or pct or dec) and x <= 10:
                continue
            ok = any(abs(abs(x) - abs(v)) <= TOL[m] + 1e-9 for m, v in known)
            shown = f"{hash_}{whole}{dec}{'%' if pct else ''}"
            claims.append(_claim(shown, "a number in the week's data", shown, ok, "ok" if ok else "unsupported number"))
    return claims


def evaluate(conn, recap_id, week_start, output, save=True):
    """Run both checks and decide whether the recap may be posted.

    Args: conn; recap_id, ai_recaps.id (used only when save); week_start; output, the recap dict;
    save, store each claim in eval_results (existing rows of that recap are deleted first, in one
    transaction, so a rerun is safe). Returns {accuracy, total, wrong: [claims], passed, note}.
    Zero claims means nothing to check: accuracy 1.0, passed True, note "no figures".
    """
    t = truth(conn, week_start)
    claims = check_figures(output, t) + check_text_numbers(output, t)
    total = len(claims)
    accuracy = sum(c["correct"] for c in claims) / total if total else 1.0
    if save:
        with conn.transaction():
            conn.execute("DELETE FROM eval_results WHERE recap_id = %s", (recap_id,))
            conn.cursor().executemany(
                "INSERT INTO eval_results (recap_id, claim, expected, actual, correct) VALUES (%s, %s, %s, %s, %s)",
                [(recap_id, c["claim"], c["expected"], c["actual"], c["correct"]) for c in claims])
    return {"accuracy": accuracy, "total": total, "wrong": [c for c in claims if not c["correct"]],
            "passed": accuracy >= ACCURACY_MIN, "note": "" if total else "no figures"}


def expected_answer(conn, q):
    """Run question q's read-only SQL (CTE `top` = the payload's breakouts, param %(w)s = week).

    Returns the single value, as float for numbers. Raises RuntimeError if the query returns no row or NULL.
    """
    row = conn.execute(f"WITH top AS ({TOP}) {q['expected_sql']}", {"w": q["week_start"]}).fetchone()
    if row is None or row[0] is None:
        raise RuntimeError(f"{q['id']}: expected answer is empty (track left the top 10?)")
    return float(row[0]) if q["kind"] == "number" else str(row[0])


def score_answer(q, expected, got):
    """True if got matches expected: numbers within TOL[metric] (0 if none), names equal ignoring case. Pure."""
    if q["kind"] == "name":
        return isinstance(got, str) and got.strip().casefold() == expected.casefold()
    try:
        x = float(str(got).replace(",", "").replace("%", "")) if not isinstance(got, bool) else None
    except ValueError:
        return False
    return x is not None and abs(x - expected) <= TOL.get(q["metric"], 0) + 1e-9


def ask_groq(question, payload):
    """Ask one question from the payload only. Returns the model's "answer" (None if unusable).

    Tries recap.MODELS in order; a failure on the first falls back to the second. Raises RuntimeError
    (error types only, never the key) if both fail. Own call, not recap.call_groq: that one is fixed to the recap prompt.
    """
    client = Groq(api_key=config.GROQ_API_KEY, max_retries=3, timeout=60)
    errors = []
    for model in MODELS:
        try:
            r = client.chat.completions.create(
                model=model, temperature=0, reasoning_effort="low", max_completion_tokens=ANSWER_TOKENS,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": ASK},
                          {"role": "user", "content": f"Question: {question}\nJSON: {json.dumps(payload, ensure_ascii=False)}"}])
            return json.loads(r.choices[0].message.content).get("answer")
        except Exception as e:  # any failure: try the next model
            errors.append(f"{model}: {type(e).__name__}")
    raise RuntimeError("Groq answer failed (" + "; ".join(errors) + ")")


def run_questions(conn, limit=None, save=True, sql_only=False):
    """Question eval: for each question, expected answer from SQL, Groq's answer from the payload, scored by code.

    Args: conn; limit, first N questions only; save, store rows in eval_results (question_id set, recap_id NULL;
    old rows of the same question ids are deleted first, one transaction); sql_only, skip Groq (prints expected).
    Prints expected vs got per question, the accuracy, and the sample size. Wrong answers are the hallucination
    log. Returns (correct, total). Live non-backfill weeks only (backfill rows are survivorship-biased).
    """
    qs = json.load(open(QUESTIONS, encoding="utf-8"))[:limit]
    payloads, rows = {}, []
    for i, q in enumerate(qs):
        exp = expected_answer(conn, q)
        if sql_only:
            print(f"{q['id']} {q['question']} -> expected {exp}")
            continue
        if i:
            time.sleep(PAUSE)
        payload = payloads.setdefault(q["week_start"], build_payload(conn, q["week_start"]))
        got = ask_groq(q["question"], payload)
        ok = score_answer(q, exp, got)
        print(f"{q['id']} {'OK   ' if ok else 'WRONG'} {q['question']} | expected {exp} | got {str(got)[:MAX_TEXT]}")
        rows.append((q["id"], q["question"], str(exp), str(got)[:MAX_TEXT], ok))
    if sql_only:
        return 0, 0
    if save:
        with conn.transaction():
            conn.execute("DELETE FROM eval_results WHERE question_id = ANY(%s)", ([r[0] for r in rows],))
            conn.cursor().executemany(
                "INSERT INTO eval_results (question_id, claim, expected, actual, correct) VALUES (%s, %s, %s, %s, %s)", rows)
    good, weeks = sum(r[4] for r in rows), len({q["week_start"] for q in qs})
    print(f"accuracy {good}/{len(rows)} = {good / len(rows):.2f}; small sample, {weeks} week{'s' * (weeks != 1)}")
    return good, len(rows)


def main():
    """CLI: evaluate a recap JSON file for a week; prints each wrong claim and the accuracy.

    Exit 0 whatever the verdict; exit 1 with a one-line message on a technical failure. Saving needs a
    recap id: --recap-id, else the latest ai_recaps row of that week.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--week")
    ap.add_argument("--file")
    ap.add_argument("--questions", action="store_true", help="run the 15-question eval instead")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sql-only", action="store_true")
    ap.add_argument("--recap-id", type=int)
    ap.add_argument("--no-save", action="store_true")
    a = ap.parse_args()
    if a.questions:
        try:
            with db.connect() as conn:
                run_questions(conn, a.limit, not a.no_save, a.sql_only)
        except Exception as e:
            sys.exit(f"evaluate failed: {type(e).__name__}: {e}")
        return
    if not (a.week and a.file):
        ap.error("--week and --file are required (or use --questions)")
    try:
        with open(a.file, encoding="utf-8") as fh:
            output = json.load(fh)
        with db.connect() as conn:
            rid = a.recap_id
            if not a.no_save and rid is None:
                row = conn.execute("SELECT max(id) FROM ai_recaps WHERE week_start = %s", (a.week,)).fetchone()
                rid = row[0]
                if rid is None:
                    raise RuntimeError("no stored recap for that week; use --recap-id or --no-save")
            r = evaluate(conn, rid, a.week, output, save=not a.no_save)
        for c in r["wrong"]:
            print(f"WRONG [{c['kind']}] {c['claim']} | expected {c['expected']} | actual {c['actual']}")
        print(f"accuracy {r['accuracy']:.2f} ({r['total'] - len(r['wrong'])}/{r['total']}), "
              f"passed {r['passed']} {r['note']}".rstrip())
    except Exception as e:
        sys.exit(f"evaluate failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
