"""Weekly run: detect breakouts, write the AI recap, check it, post to Discord.

Run: python -m src.weekly [--dry-run] [--no-llm] [--allow-partial]
  --dry-run        print the message, send nothing, keep nothing in the database
  --no-llm         skip the recap (breakouts only)
  --allow-partial  skip the guard that the last Sunday's chart is loaded (judges the latest date before it)
Depends on: breakout, recap, evaluate, discord, db, config (DASHBOARD_URL, optional).
Used by: .github/workflows/weekly.yml.
A recap that fails the accuracy check, or cannot be made, is left out; a week already posted
is never posted again (ai_recaps.posted).
"""
import argparse
import contextlib
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from src import breakout, config, db, discord, evaluate, recap

MAX_CHARS = 3500  # about 2 Discord messages
LIST_SIZES = (5, 3, 2, 1)  # trim the song lists to fit, never the recap check


def last_sunday(today=None):
    """Return the most recent Sunday on or before today (Manila), the day the weekly run judges.

    Args: today, date (default: today in Manila). Returns a date.
    """
    today = today or datetime.now(ZoneInfo("Asia/Manila")).date()
    return today - timedelta(days=(today.weekday() + 1) % 7)


def _line(f):
    """One breakout as text: rank, song, artist, why flagged, climb and growth."""
    why = "stream surge" if f["reason"] == "growth_z" else "rank climb"
    bits = [why]
    if f["growth"] is not None:
        bits.append(f"streams {f['growth']:+.1%} vs 7 days ago")
    if f["rank_change_7d"] is not None:
        bits.append(f"{f['rank_change_7d']:+d} ranks")
    return f"#{f['rank']} {f['track']} - {f['artist']} ({', '.join(bits)})"


def build_message(week_start, market, flags, recap_output, eval_result, dashboard_url):
    """Build the Discord text. Pure: no database, no network.

    Args: week_start, date; market, dict with optional total_streams and verified_opm_share (percent)
    or None; flags, list of dicts from breakout.flag_breakouts, in rank order; recap_output, the
    recap dict or None; eval_result, evaluate.evaluate's dict, {"unavailable": True} when the recap
    call failed, or None when no recap was tried; dashboard_url, str or None.
    Returns text of about MAX_CHARS or less (song lists are trimmed first), with "@" removed.
    The recap text appears only when eval_result passed.
    """
    recap_lines = []
    if eval_result and eval_result.get("unavailable"):
        recap_lines = ["Recap unavailable this week"]
    elif eval_result and not eval_result["passed"]:
        recap_lines = [f"Recap withheld: accuracy {eval_result['accuracy']:.0%}, "
                       f"{len(eval_result['wrong'])} claims did not match the data"]
    elif eval_result and recap_output:
        recap_lines = [recap_output["summary_trending"], recap_output["summary_opm"], *recap_output["recommendations"]]

    market_bits = []
    if market and market.get("verified_opm_share") is not None:
        market_bits.append(f"verified OPM share of streams {market['verified_opm_share']:.1f}%")
    if market and market.get("total_streams") is not None:
        market_bits.append(f"total streams {market['total_streams']:,}")

    for n in LIST_SIZES:
        end = week_start + timedelta(days=6)
        lines = [f"OPM Breakout Tracker: week of {week_start.strftime('%b %d')} to {end.strftime('%b %d')} "
                 f"(as of {end.strftime('%A %b %d')})"]
        if market_bits:
            lines.append("Market: " + ", ".join(market_bits))
        if not flags:
            lines += ["", "No breakouts this week."]
        else:
            shown = flags[:n]
            verified = [f for f in flags if f["verified_opm"]]
            lines += ["", f"Trending (top {len(shown)} of {len(flags)} breakouts)"]
            lines += [_line(f) + (" [OPM]" if f["verified_opm"] else "") for f in shown]
            extra = [f for f in verified if f not in shown]
            if not verified:
                lines += ["", "No verified OPM breakouts this week."]
            elif not extra:
                lines += ["", f"All {len(verified)} verified OPM breakouts are in the list above (marked [OPM])"]
            else:
                lines += ["", f"Verified OPM breakouts ({len(verified)} total)"] + [_line(f) for f in extra[:n]]
        if recap_lines:
            lines += ["", *recap_lines]
        if dashboard_url:
            lines += ["", f"Full dashboard: {dashboard_url}"]
        text = "\n".join(lines).replace("@", "")
        if len(text) <= MAX_CHARS:
            break
    return text


def _market(conn, judged):
    """Total streams and verified OPM share (percent) on the judged date, from v_opm_share, or None."""
    row = conn.execute("SELECT total_streams, verified_opm_share FROM v_opm_share WHERE date = %s", (judged,)).fetchone()
    if row is None:
        return None
    return {"total_streams": row[0], "verified_opm_share": None if row[1] is None else row[1] * 100}


def _mark_posted(conn, week, rid):
    """Record that the week was posted, so a rerun does not post it again.

    Args: conn, open connection; week, date; rid, ai_recaps id or None. Updates the recap row, or,
    when there is none (--no-llm, Groq failed, no breakouts), inserts a placeholder row (model 'none').
    """
    if rid:
        conn.execute("UPDATE ai_recaps SET posted = true WHERE id = %s", (rid,))
    else:
        conn.execute("INSERT INTO ai_recaps (week_start, model, output_json, posted) "
                     "VALUES (%s, 'none', '{}'::jsonb, true)", (week,))


def run(conn, dry_run, no_llm, allow_partial):
    """Do the weekly run on an open connection. Returns the exit status (0 ok, 1 stopped).

    Writes the week's breakouts and recap unless dry_run (the caller rolls those back then).
    Prints a short summary. Raises on database or Discord failure.
    """
    chart = breakout._frame(conn, "SELECT date, track_key, track, artist, rank, opm_label, opm_verified, "
                                  "rank_change_7d, stream_growth_7d FROM v_chart_movement")
    videos = breakout._frame(conn, "SELECT d.date, f.track_key, f.views "
                                   "FROM fact_video_daily f JOIN dim_date d USING (date_key)")
    # always judge the last Sunday, whatever newer days are loaded (flag_breakouts judges the latest date)
    sunday = last_sunday()
    chart, videos = chart[chart["date"] <= sunday], videos[videos["date"] <= sunday]
    if not (chart["date"] == sunday).any():
        msg = f"Sunday chart {sunday} is not loaded yet"
        if dry_run or allow_partial:
            print(f"warning: {msg}")
        else:
            print(f"weekly stopped: {msg}")
            return 1
    info, flags = breakout.flag_breakouts(chart, videos)
    week = info["week_start"]

    if conn.execute("SELECT 1 FROM ai_recaps WHERE week_start = %s AND posted", (week,)).fetchone():
        print(f"week of {week} already posted, nothing to do")
        return 0

    breakout.write(conn, week, flags)  # the recap and its check read the stored breakouts

    recap_output, eval_result, rid, status = None, None, None, "skipped"
    if not no_llm and flags:
        try:
            out, model, pt, ct = recap.call_groq(recap.build_payload(conn, week))
            recap_output = recap.sanitize(out)
            if not dry_run:
                rid = recap.save(conn, week, model, pt, ct, recap_output)
            eval_result = evaluate.evaluate(conn, rid, week, recap_output, save=not dry_run)
            status = "posted" if eval_result["passed"] else "withheld"
        except RuntimeError as e:  # Groq failed: breakouts go out alone
            print(f"recap failed: {e}")
            recap_output, eval_result, status = None, {"unavailable": True}, "unavailable"

    message = build_message(week, _market(conn, info["judged"]), flags, recap_output, eval_result,
                            config.DASHBOARD_URL)
    chunks = discord.post(message, dry_run=dry_run)
    if not dry_run:
        _mark_posted(conn, week, rid)
    acc = f"{eval_result['accuracy']:.0%}" if eval_result and "accuracy" in eval_result else "-"
    print(f"summary: {len(flags)} breakouts, recap {status}, accuracy {acc}, "
          f"{chunks} message(s) {'would be ' if dry_run else ''}sent")
    return 0


def main():
    """CLI entry point. Exits 1 with a one-line message on any failure (never prints secrets)."""
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--allow-partial", action="store_true")
    a = p.parse_args()
    try:
        with db.connect() as conn:
            # dry run: everything runs, then the database changes are rolled back
            with conn.transaction(force_rollback=True) if a.dry_run else contextlib.nullcontext():
                code = run(conn, a.dry_run, a.no_llm, a.allow_partial)
        sys.exit(code)
    except psycopg.Error as e:
        sys.exit(f"weekly failed: {type(e).__name__}: "
                 f"{e.diag.message_primary or 'connection or client error (details hidden)'}")
    except Exception as e:
        sys.exit(f"weekly failed: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
