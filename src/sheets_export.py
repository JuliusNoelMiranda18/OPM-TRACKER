"""Copy the 17 dashboard views into a Google Sheet, one tab per view, replaced on every run.

Depends on: gspread, src.config (GSHEET_ID, GOOGLE_SERVICE_ACCOUNT_JSON / _FILE), src.db.connect.
Used by: the second step of .github/workflows/daily.yml; `python -m src.sheets_export`.
"""
import json
import sys
from datetime import date, datetime
from decimal import Decimal

import gspread

from src import config, db

VIEWS = ["v_overview_daily", "v_opm_share", "v_verified_opm", "v_breakout_watch",
         "v_breakout_precision", "v_artist_tracks", "v_data_health",
         "v_climbers", "v_new_songs",
         "v_opm_depth", "v_verified_growers", "v_verified_new",
         "v_breakout_top", "v_leadlag_status", "v_top_artists", "v_health_summary", "v_verified_top"]


def _cell(v):
    """Convert one database value to a Sheet cell.

    None -> '', datetime/date -> ISO text (read as a real date by USER_ENTERED), Decimal -> float.
    Text starting with = + - @ gets a leading quote so it is stored as text, not a formula.
    """
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def read_views():
    """Return {view: [header, *rows]} for every view, converted by _cell.

    Raises psycopg.Error / RuntimeError on database trouble (nothing is written to the Sheet yet).
    """
    out = {}
    with db.connect() as conn:
        for v in VIEWS:
            cur = conn.execute(f"SELECT * FROM {v}")  # names come from VIEWS, not input
            out[v] = [[c.name for c in cur.description]] + [[_cell(x) for x in r] for r in cur.fetchall()]
    return out


def _client():
    """Return a gspread client from the key JSON string if set, else the key file.

    Raises RuntimeError if GSHEET_ID or both credentials are missing. The key is never printed.
    """
    if not config.GSHEET_ID:
        raise RuntimeError("GSHEET_ID is not set")
    if config.GOOGLE_SERVICE_ACCOUNT_JSON:
        return gspread.service_account_from_dict(json.loads(config.GOOGLE_SERVICE_ACCOUNT_JSON))
    if config.GOOGLE_SERVICE_ACCOUNT_FILE:
        return gspread.service_account(filename=config.GOOGLE_SERVICE_ACCOUNT_FILE)
    raise RuntimeError("Set GOOGLE_SERVICE_ACCOUNT_JSON or GOOGLE_SERVICE_ACCOUNT_FILE")


def export():
    """Fetch all views, then replace each tab's contents (tab created if missing).

    Per tab: clear, resize to fit, one update call. The default 'Sheet1' is deleted last.
    Returns {view: data row count}. Raises on database or Sheets API errors.
    """
    data = read_views()  # all reads first: a DB failure never leaves half-cleared tabs
    sh = _client().open_by_key(config.GSHEET_ID)
    tabs = {w.title: w for w in sh.worksheets()}
    for v, values in data.items():
        ws = tabs.get(v) or sh.add_worksheet(v, rows=1, cols=1)
        ws.clear()
        ws.resize(rows=len(values), cols=len(values[0]))
        ws.update(values, "A1", value_input_option="USER_ENTERED")
    if "Sheet1" in tabs and "Sheet1" not in data:
        sh.del_worksheet(tabs["Sheet1"])
    return {v: len(values) - 1 for v, values in data.items()}


if __name__ == "__main__":
    try:
        for name, n in export().items():
            print(f"{name}: {n} rows")
    except Exception as e:
        print(f"sheets_export failed: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
