"""Build Page 1 (Trending) of the Tableau dashboard as dashboards/opm-tracker.twbx.

Two steps, both run with the cwtwb venv (~/.venvs/cwtwb/bin/python), never the project .venv:
  python scripts/build_workbook.py export   # DB views (same as the Sheet tabs) -> data/cache/tableau_pages_1.xlsx
  python scripts/build_workbook.py build    # xlsx -> .hyper extract -> packaged .twbx, validated locally against the Tableau XSD
Tableau Public refuses live connections, so the data source is a Hyper extract bundled in the .twbx.
Depends on: cwtwb 0.29.0a4 and tableauhyperapi (both outside requirements.txt), pandas, src.db (read-only SELECT).
Used by: nobody (run by hand). Never uses cwtwb's Tableau Cloud upload or validate_workbook_api.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "cache" / "tableau_pages_1.xlsx"  # data/ is not ignored as a whole; data/cache/ is
HYPER = ROOT / "data" / "cache" / "tableau_pages_1.hyper"
TWB = ROOT / "dashboards" / "opm-tracker.twbx"
VIEWS = ["v_overview_daily", "v_opm_share", "v_climbers", "v_new_songs", "v_opm_depth", "v_verified_growers",
         "v_breakout_top", "v_leadlag_status", "v_artist_tracks", "v_top_artists",
         "v_health_summary", "v_data_health", "v_verified_top"]  # same names as the Google Sheet tabs


def export_xlsx():
    """Write one xlsx sheet per view in VIEWS, same column names as the views.

    Reads the database with SELECT only. Returns {view: row count}.
    Raises RuntimeError / psycopg.Error if the database is unreachable.
    """
    import pandas as pd
    sys.path.insert(0, str(ROOT))
    from src import db
    XLSX.parent.mkdir(parents=True, exist_ok=True)
    counts = {}
    with db.connect() as conn, pd.ExcelWriter(XLSX) as xw:
        for v in VIEWS:
            cur = conn.execute(f"SELECT * FROM {v}")  # names come from VIEWS
            df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
            for c in df.columns:  # Excel has no time zones (v_data_health.started_at)
                if getattr(df[c].dtype, "tz", None) is not None:
                    df[c] = df[c].dt.tz_localize(None)
            df.to_excel(xw, sheet_name=v, index=False)
            counts[v] = len(df)
    return counts


def caption(table, col, taken):
    """Tableau's name for a Sheet column: `total_streams` -> `Total Streams`, `rank_change_7d` -> `Rank Change 7D`.

    A name already used by an earlier table gets ` (V!Opm!Share)`: the table name, `_` -> `!`, title case
    (seen in Tableau: `Date (V!Opm!Share)`, `Chart Date (V!New!Songs)`). `taken` is the set of names so far; it is updated.
    """
    cap = col.replace("_", " ").title()
    if cap in taken:
        cap += f" ({table.replace('_', '!').title()})"
    taken.add(cap)
    return cap


def xlsx_to_hyper():
    """Write one Hyper table (Extract.<name>) per xlsx sheet, with real types.

    Columns are named as Tableau names the Google Sheet's columns (see caption()), so "Replace Data Source"
    to the Sheet keeps every field, calc and shelf. Datetime columns with no time part become DATE, other datetimes TIMESTAMP; ints and floats whose non-null values are all whole BIG_INT (NULL kept), other
    floats DOUBLE (NaN -> NULL), bool BOOL, everything else TEXT. Returns the Hyper path.
    """
    import pandas as pd
    from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType,
                                 TableDefinition, TableName, Telemetry)
    HYPER.unlink(missing_ok=True)
    taken = set()  # column names so far, for duplicates across tables
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp, \
            Connection(hp.endpoint, str(HYPER), CreateMode.CREATE_AND_REPLACE) as conn:
        conn.catalog.create_schema_if_not_exists("Extract")
        for v in VIEWS:
            df = pd.read_excel(XLSX, sheet_name=v)
            cols, conv = [], []
            for c in df.columns:
                k = df[c].dtype.kind
                if k == "M":
                    date_only = (df[c].dropna() == df[c].dropna().dt.normalize()).all()
                    t = SqlType.date() if date_only else SqlType.timestamp()
                    f = (lambda x: None if pd.isna(x) else x.date()) if date_only else \
                        (lambda x: None if pd.isna(x) else x.to_pydatetime())
                elif k == "b":
                    t, f = SqlType.bool(), bool
                elif k in "iu":
                    t, f = SqlType.big_int(), int
                elif k == "f" and (df[c].dropna() % 1 == 0).all():  # NaN made pandas float; Tableau types the Sheet column integer
                    t, f = SqlType.big_int(), lambda x: None if pd.isna(x) else int(x)
                elif k == "f":
                    t, f = SqlType.double(), lambda x: None if pd.isna(x) else float(x)
                else:
                    t, f = SqlType.text(), lambda x: None if pd.isna(x) else str(x)
                cols.append(TableDefinition.Column(caption(v, str(c), taken), t))
                conv.append(f)
            td = TableDefinition(TableName("Extract", v), cols)
            conn.catalog.create_table(td)
            with Inserter(conn, td) as ins:
                ins.add_rows([[f(x) for f, x in zip(conv, row)] for row in df.itertuples(index=False)])
                ins.execute()
    return HYPER


# Design system (docs/tableau-page1-design.md)
CANVAS, CARD, LINE, TEXT, SECOND, ACCENT, OTHER = ("#121212", "#1C1C1E", "#2C2C2E", "#FFFFFF", "#B3B3B3",
                                                  "#1ED760", "#5A5A5E")
NEUTRAL = "#8FA3B8"  # light gray-blue: total streams (not verified OPM, so not green)
FONT, HEAD_FONT = "Tableau Book", "Tableau Semibold"  # Tableau's own families: ship with Tableau and Public
LATEST = "[Date] = [Latest Chart Date] AND [Source] <> 'backfill'"  # latest chart day of v_overview_daily, no backfill
D = "[Date (V!Opm!Share)]"  # date column of the v_opm_share table, as Tableau names the duplicate (see caption())
FOOTER3 = ["Source: weekly breakout flags (streams jump or rank climb) from the Spotify Philippines chart via kworb. Flags are not predictions.",
           "Growth score = how far the week's streams sit above the song's normal; green bars are verified OPM songs."]
A = " (V!Artist!Tracks)"  # suffix Tableau gives the v_artist_tracks columns that v_overview_daily already has (see caption())
FOOTER4 = ["Source: Spotify Philippines chart via kworb, daily rows only. Artist = the credited name, so collaborations are their own artist.",
           "An artist is verified when half their streams come from verified songs (Filipino artist or Tagalog lyrics, confirmed)."]
AMBER, FAIL = "#F2A93B", "#E4572E"  # Page 5 only: warning amber, failed-run red (green stays "verified OPM")
FOOTER5 = ["Source: the pipeline's own run log and data-quality checks. Every load is validated before it is stored, writes are upserts (safe to repeat),",
           "and the Dec 7 gap shows as a warning."]
FOOTER = ["Source: Spotify Philippines daily chart via kworb. Dec 7 not collected.",
          "Verified OPM: Filipino artist or Tagalog lyrics, confirmed by hand. Re-entries show no movement."]
FOOTER2 = ["Share = verified OPM streams over all top-200 streams; a minimum, since songs not yet confirmed count as not verified.",
           "Growth = streams against the same weekday a week earlier. Chart tiers use the PH rank of the latest chart day."]


PAD = "\u00a0\u00a0"  # non-breaking spaces: a bar label starts clear of its bar
SEP = '"  ·  "'  # separator inside the view's "track  ·  artist" texts (5 characters)


def _cut(expr, n):
    """Tableau formula: string expression cut to n characters with an ellipsis."""
    return f'(IF LEN({expr}) > {n} THEN LEFT({expr}, {n - 1}) + "…" ELSE {expr} END)'


def _before(expr):
    """Tableau formula: the part of "a  ·  b" before the separator (the whole text when there is none)."""
    return f'(IF CONTAINS({expr}, {SEP}) THEN LEFT({expr}, FIND({expr}, {SEP}) - 1) ELSE {expr} END)'


def _after(expr):
    """Tableau formula: the part of "a  ·  b" after the first separator (empty when there is none)."""
    return f'(IF CONTAINS({expr}, {SEP}) THEN MID({expr}, FIND({expr}, {SEP}) + 5) ELSE "" END)'


def _at(day, measure):
    """Tableau formula: the v_opm_share measure on one chart day, summed (one row per day)."""
    return f"SUM(IF {D} = [{day}] THEN [{measure}] END)"


def _delta(unit, change, fmt):
    """Tableau string formula: signed change vs the previous chart day, or a note when there is none."""
    return (f'IF ISNULL({change}) THEN "No previous day" ELSE '
            f'(IF {change} >= 0 THEN "+" ELSE "" END) + {fmt} + "{unit} vs previous day" END')


def add_calcs(ed, fail_bar):
    """Add the calculated fields: chart days, per-day values, delta texts, WoW growth, OPM status, table filter.

    fail_bar = rows value drawn for a failed run on Page 5 (a failed run has no rows, its bar would be zero height).
    """
    f = ed.add_calculated_field
    # scorecards (v_opm_share)
    f("Latest chart day", f"{{FIXED : MAX({D})}}", "date")
    f("Previous chart day", f"{{FIXED : MAX(IF {D} < [Latest chart day] AND NOT ISNULL([Total Streams]) THEN {D} END)}}", "date")
    f("Chart date text", '"Data as of " + LEFT(DATENAME("month", [Latest chart day]), 3) + " " + '
      'STR(DAY([Latest chart day]))', "string", role="measure")
    f("Share latest", _at("Latest chart day", "Verified Opm Share"), "real", default_format="0.0%")
    f("Share previous", _at("Previous chart day", "Verified Opm Share"), "real", default_format="0.0%")
    f("Share change text", _delta(" pts", "([Share latest] - [Share previous])",
                                  "STR(ROUND(([Share latest] - [Share previous]) * 100, 1))"), "string", role="measure")
    # big numbers are strings: Tableau ignores a field's number format inside label runs
    f("Share text", 'STR(ROUND([Share latest] * 100, 1)) + "%"', "string", role="measure")
    f("Streams latest", _at("Latest chart day", "Total Streams"), "real", default_format='#,##0.0,,"M"')
    f("Streams text", 'STR(ROUND([Streams latest] / 1000000, 1)) + "M"', "string", role="measure")
    f("Streams previous", _at("Previous chart day", "Total Streams"), "real")
    f("Streams change text", _delta("%", "([Streams latest] / [Streams previous] - 1)",
                                    "STR(ROUND(([Streams latest] / [Streams previous] - 1) * 100, 1))"), "string", role="measure")
    # week over week: NULL (shown as a note) while the day exactly 7 days earlier is not stored
    f("Streams 7 days earlier", _at("Latest chart day", "Total Streams").replace(
        f"{D} = [Latest chart day]", f"{D} = DATEADD('day', -7, [Latest chart day])"), "real")
    f("Week over week growth", "IF [Streams 7 days earlier] > 0 THEN [Streams latest] / [Streams 7 days earlier] - 1 END",
      "real", default_format="0.0%")
    f("Week over week text", 'IF ISNULL([Week over week growth]) THEN "Week over week: not enough days yet" ELSE '
      '"Week over week: " + (IF [Week over week growth] >= 0 THEN "+" ELSE "" END) + '
      'STR(ROUND([Week over week growth] * 100, 1)) + "%" END', "string", role="measure")
    f("Songs latest", _at("Latest chart day", "Verified Opm Songs"), "real", default_format="0")
    f("Songs text", "STR([Songs latest])", "string", role="measure")
    f("Songs previous", _at("Previous chart day", "Verified Opm Songs"), "real")
    f("Songs change text", _delta("", "([Songs latest] - [Songs previous])",
                                  "STR([Songs latest] - [Songs previous])"), "string", role="measure")
    # one string for the market line (fields used only inside label runs do not render)
    f("Market line text", '"Verified OPM share of streams (at least): " + [Share text] + IF ISNULL([Share previous]) THEN "" ELSE '
      '"  (" + [Share change text] + ")" END', "string", role="measure")
    # Page 1 line: the whole market, from v_overview_daily alone (latest chart day, no backfill)
    f("Trend line text", f'"Top 200 streamed " + STR(ROUND(SUM(IF {LATEST} THEN [Streams] END) / 1000000, 1)) + "M on the latest day  ·  #1 " + '
      f'MAX(IF {LATEST} AND [Rank] = 1 THEN [Artist] END) + "  ·  " + '
      f'STR(SUM(IF {LATEST} AND [Opm Label] = \'opm\' AND [Opm Verified] THEN 1 ELSE 0 END)) + " of the top 200 are verified OPM"',
      "string", role="measure")
    # trend and table (v_overview_daily)
    f("OPM status", "IF [Opm Label] = 'opm' AND [Opm Verified] THEN 'Verified' ELSE 'Other' END", "string")
    # line chart: day axis, and a label on the latest day only (MAX over a string keeps the line unbroken)
    f("Day", D, "date", role="dimension")
    f("End label", f"MAX(IF {D} = [Latest chart day] THEN STR(ROUND([Verified Opm Share] * 100, 1)) + \"%\" END)",
      "string", role="measure")
    f("Streams daily M", "[Total Streams] / 1000000", "real", default_format='0"M"')  # Page 1 total-streams line
    f("End streams label", f"MAX(IF {D} = [Latest chart day] THEN STR(ROUND([Total Streams] / 1000000, 1)) + \"M\" END)", "string", role="measure")
    # Page 2: one text per depth row (v_opm_depth); Bucket sort is negative so a descending sort gives Top 10 first
    f("Depth label", '[Bucket] + "  ·  " + [Depth Text] + "  ·  " + STR(ROUND([Verified Share] * 100)) + "% of streams"', "string", role="dimension")
    f("Bucket sort", "0 - [Bucket Order]", "real")
    f("Show in table", f"{LATEST} AND [Rank] <= 10", "boolean", role="dimension")
    f("Share pct", "[Verified Opm Share] * 100", "real", default_format='0"%"')  # axis shows 70% not 0.7
    f("Song label", 'STR([Rank]) + "  " + [Track]', "string", role="dimension")
    f("Streams M", 'STR(ROUND(SUM([Streams]) / 1000000, 1)) + "M"', "string", role="measure")
    # rank movement over 7 days: NEW (on the chart 7 days or less and no rank 7 days ago), up/down arrow, dash = unchanged, blank = no earlier rank
    f("Move text", 'IF [Days On Chart] <= 7 AND ISNULL([Rank Change 7D]) THEN "NEW" ELSEIF ISNULL([Rank Change 7D]) THEN "" ELSEIF [Rank Change 7D] > 0 '
      'THEN "▲ " + STR([Rank Change 7D]) ELSEIF [Rank Change 7D] < 0 THEN "▼ " + STR(ABS([Rank Change 7D])) ELSE "–" END',
      "string", role="dimension")
    # Page 3: header week, one slim line, lead-lag status (v_breakout_top / v_leadlag_status; strings only)
    f("Flag week text", '"Week of " + LEFT(DATENAME("month", MAX([Flag Week])), 3) + " " + STR(DAY(MAX([Flag Week])))', "string", role="measure")
    f("Flags line text", 'STR(MAX([Flags Total])) + " songs flagged this week  ·  top 8 by growth score"', "string", role="measure")
    f("Leadlag line", 'STR(MIN(MAX([Leadlag Dates]), MAX([Leadlag Needed]))) + " of " + STR(MAX([Leadlag Needed])) + " days collected"', "string", role="measure")
    # flagged list: "track  ·  artist" split so the 300 px row header holds the track only (cut at 34 characters) and the bar label gets the artist
    sep = '"  ·  "'
    f("Flag track", f'IF CONTAINS([Flag Label], {sep}) THEN (IF LEN(LEFT([Flag Label], FIND([Flag Label], {sep}) - 1)) > 34 THEN '
      f'LEFT([Flag Label], 33) + "…" ELSE LEFT([Flag Label], FIND([Flag Label], {sep}) - 1) END) ELSE [Flag Label] END', "string", role="dimension")
    f("Flag bar text", f'"{PAD}" + IF CONTAINS(MAX([Flag Label]), {sep}) THEN (IF LEN(MID(MAX([Flag Label]), FIND(MAX([Flag Label]), {sep}) + 5)) > 20 THEN '
      f'LEFT(MID(MAX([Flag Label]), FIND(MAX([Flag Label]), {sep}) + 5), 19) + "…" ELSE MID(MAX([Flag Label]), FIND(MAX([Flag Label]), {sep}) + 5) END '
      f'+ "  ·  " + MAX([Flag Text])) ELSE MAX([Flag Text]) END', "string", role="measure")
    # side-panel bars (Page 1 Climbers / New songs, Page 2 Growers): row header = track (cut 22), label after the bar = artist (cut 12) + the short value
    f("Mover track", _cut(_before("[Mover Label]"), 22), "string", role="dimension")
    f("Mover bar text", f'"{PAD}" + {_cut(_after("MAX([Mover Label])"), 12)} + "  ·  " + {_before("MAX([Mover Text])")}', "string", role="measure")
    f("New track", _cut("[New Label]", 22), "string", role="dimension")
    f("New bar text", f'"{PAD}" + {_cut(_before("MAX([New Text])"), 12)} + "  ·  " + {_after("MAX([New Text])")}', "string", role="measure")
    f("Grow track", _cut(_before("[Grow Label]"), 22), "string", role="dimension")
    f("Grow bar text", f'"{PAD}" + {_cut(_after("MAX([Grow Label])"), 12)} + "  ·  " + {_before("MAX([Grow Text])")}', "string", role="measure")
    # Page 2 ranking: "n  track" cut 30; label = artist (cut 16) + "PH #r  ·  x.xM"
    f("Vtop track", _cut("[Vtop Label]", 30), "string", role="dimension")
    f("Vtop bar text", f'"{PAD}" + {_cut(_before("MAX([Vtop Text])"), 16)} + "  ·  " + {_after("MAX([Vtop Text])")}', "string", role="measure")
    # Page 4 (v_artist_tracks, columns carry the suffix A): the picked artist's daily rows only, no backfill
    f("Picked artist", f"[Artist{A}] = [Artist pick] AND [Source{A}] <> 'backfill'", "boolean", role="dimension")
    f("Artist day", f"[Date{A}]", "date", role="dimension")
    f("Artist streams M", f"[Streams{A}] / 1000000", "real", default_format='0.0"M"')
    f("Artist track status", f"IF [Opm Label{A}] = 'opm' AND [Opm Verified{A}] THEN 'Verified' ELSE 'Other' END", "string", role="dimension")
    f("Artist title 1", 'MAX([Artist pick] + ": streams by day")', "string", role="measure")  # dynamic card titles (text sheets)
    f("Artist title 2", 'MAX([Artist pick] + ": tracks on the chart")', "string", role="measure")
    f("Artist top text", f'"{PAD}" + STR(MAX([Artist Songs])) + IF MAX([Artist Songs]) = 1 THEN " song" ELSE " songs" END + "  ·  " + '
      'STR(ROUND(SUM([Artist Streams]) / 1000000, 1)) + "M"', "string", role="measure")  # short: the old "top: track" text was cut off
    f("Artist track short", _cut(f"[Track{A}]", 30), "string", role="dimension")
    f("Artist track text", f'"\u00a0\u00a0best #" + STR(MIN([Rank{A}])) + "  ·  peak " + STR(ROUND(MAX([Streams{A}]) / 1000000, 1)) + "M  ·  " + STR(COUNT([Date{A}])) + " days"',
      "string", role="measure")
    # Page 5 (v_health_summary / v_data_health): constant bar, ordered rows, header texts, last-14-runs filter
    f("Health bar", "[Health Order] * 0 + 0.02", "real")  # dot near the left edge of a 0 to 1 axis; the label reads to its right
    f("Health label", f'"{PAD * 2}" + [Health Text]', "string", role="dimension")  # 4 spaces of gap; the label sits right of the dot now text-align is gone
    f("Health sort", "0 - [Health Order]", "real")
    # one-line strip: checks summary, last run, songs loaded, chart age (Health Order 1, 4, 2 texts from the view)
    f("Health line", 'STR(SUM(IF [Health Status] = "ok" THEN 1 ELSE 0 END)) + " of " + STR(COUNT([Health Check])) + " checks OK, " + '
      'STR(SUM(IF [Health Status] = "warn" THEN 1 ELSE 0 END)) + IF SUM(IF [Health Status] = "warn" THEN 1 ELSE 0 END) = 1 THEN " warning" ELSE " warnings" END + '
      '"   ·   Last run: " + MAX(IF [Health Order] = 1 THEN [Health Text] END) + "   ·   Songs: " + MAX(IF [Health Order] = 4 THEN [Health Text] END) + '
      '"   ·   " + MAX(IF [Health Order] = 2 THEN [Health Text] END)', "string", role="measure")
    f("Last run text", '"Last run: " + LEFT(DATENAME("month", MAX([Run Date])), 3) + " " + STR(DAY(MAX([Run Date])))', "string", role="measure")
    f("Run", '"#" + RIGHT("   " + STR([Run Id]), 3)', "string", role="dimension")  # space-padded to 3 so the text sorts like the number (9, 10, 100)
    f("Rows plot", f"IF [Status] = 'success' THEN ZN([Rows Loaded]) ELSE {fail_bar} END", "real")  # failed runs load nothing: a fixed small bar keeps them visible
    f("Run label", 'IF MAX([Status]) = "success" THEN STR(SUM([Rows Loaded])) ELSE "failed" END', "string", role="measure")
    f("Run status", "IF [Status] = 'success' THEN 'Success' ELSE 'Failed' END", "string", role="dimension")
    f("Recent run", "[Run Id] > {FIXED : MAX([Run Id])} - 14", "boolean", role="dimension")
    f("Bar label", 'MAX([Artist]) + "  ·  " + [Streams M] + "   " + MAX([Move text])', "string", role="measure")


def tip(ed, sheet, name, field):
    """Two-line tooltip: bold name, then the value. No raw field names."""
    ed.configure_custom_tooltip(sheet, [{"text": name, "bold": True, "fontname": FONT}, {"text": "\n"},
                                        {"field": field, "fontname": FONT}])


def dark(ed, sheet, hdr=(), size="12", **kw):
    """Style a chart worksheet: card background, grey axis/header text, no borders. kw go to configure_worksheet_style."""
    text = {"color": SECOND, "font-family": FONT, "font-size": size}
    ed.configure_worksheet_style(sheet, background_color=CARD, hide_borders=True, hide_col_field_labels=True,
                                 hide_row_field_labels=True, label_formats=[text],
                                 header_formats=[{**text, "color": TEXT}, *hdr], **kw)


def build():
    """Generate dashboards/opm-tracker.twbx (Hyper extract bundled) from the xlsx and validate it against the Tableau XSD.

    Raises SystemExit if the xlsx is missing or validation fails.
    """
    from cwtwb.twb_editor import TWBEditor
    import pandas as pd
    if not XLSX.exists():
        sys.exit(f"{XLSX} missing: run `export` first")
    ed = TWBEditor("")
    ed.clear_worksheets()
    ed.set_hyper_connection(str(xlsx_to_hyper()), tables=[{"name": v} for v in VIEWS],
                            relationships=[{"left": VIEWS[0], "right": VIEWS[1], "keys": [("Date", "Date (V!Opm!Share)")]},
                                           *({"left": VIEWS[0], "right": t, "keys": [("Date", c)]}
                                             for t, c in zip(VIEWS[2:], ("Chart Date", "Chart Date (V!New!Songs)", "Chart Date (V!Opm!Depth)", "Chart Date (V!Verified!Growers)"))),
                                           # Page 3: Flag Week is a weekly date, so it rarely matches a chart date; no sheet uses two tables
                                           {"left": VIEWS[0], "right": "v_breakout_top", "keys": [("Date", "Flag Week")]},
                                           {"left": VIEWS[0], "right": "v_leadlag_status", "keys": [("Date", "Leadlag Asof")]},
                                           # Page 4: v_artist_tracks repeats v_overview_daily's column names, so its date has the suffix; v_top_artists is a view of its own
                                           {"left": VIEWS[0], "right": "v_artist_tracks", "keys": [("Date", f"Date{A}")]},
                                           {"left": VIEWS[0], "right": "v_top_artists", "keys": [("Date", "Artist Date")]},
                                           # Page 5: health_asof is the latest chart date; v_data_health has only run_date (no twin name, so no suffix)
                                           {"left": VIEWS[0], "right": "v_health_summary", "keys": [("Date", "Health Asof")]},
                                           {"left": VIEWS[0], "right": "v_data_health", "keys": [("Date", "Run Date")]},
                                           # Page 2 ranking card: vtop_date is the last column of v_verified_top
                                           {"left": VIEWS[0], "right": "v_verified_top", "keys": [("Date", "Vtop Date")]}])
    arts = pd.read_excel(XLSX, sheet_name="v_artist_tracks")["artist"].dropna().unique()
    tops = pd.read_excel(XLSX, sheet_name="v_top_artists")
    pick = next((a for a, st in zip(tops["artist_name"], tops["artist_status"]) if st == "Verified"), tops["artist_name"].iloc[0])  # top verified artist
    # the picker is a parameter (a dashboard quick filter cannot be shared by two sheets in cwtwb); list = every artist in the data at build time
    ed.add_parameter("Artist pick", datatype="string", default_value=pick, domain_type="list", allowed_values=sorted(arts))
    rtop = float(pd.read_excel(XLSX, sheet_name="v_data_health").nlargest(14, "run_id")["rows_loaded"].max()) or 1  # last 14 runs only (an old backfill run loaded thousands)
    add_calcs(ed, max(int(rtop * 0.12), 1))
    frames = {"Climbers": pd.read_excel(XLSX, sheet_name="v_climbers"),  # same data as the Hyper tables, for the axis maximum
              "New songs": pd.read_excel(XLSX, sheet_name="v_new_songs")}

    # Page 3 text sheets: header week block, slim flags line, lead-lag status card
    ed.add_worksheet("Flag week")
    runs = [{"field": "Flag week text", "fontname": FONT, "fontsize": 14, "fontcolor": TEXT}, {"text": "\n"},
            {"text": "Weekly flags, updated Wednesdays", "fontname": FONT, "fontsize": 11, "fontcolor": SECOND}]
    ed.configure_chart("Flag week", mark_type="Text", label="Flag week text", label_runs=runs)
    ed.configure_worksheet_style("Flag week", background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": "right", "vertical-align": "top"})
    ed.add_worksheet("Flags line")
    ed.configure_chart("Flags line", mark_type="Text", label="Flags line text",
                       label_runs=[{"field": "Flags line text", "fontname": FONT, "fontsize": 12, "fontcolor": TEXT}])
    ed.configure_worksheet_style("Flags line", background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": "left", "vertical-align": "top"})
    ed.add_worksheet("Lead lag")  # status line only; the card title and caption are text zones (same structure as the flags card)
    ed.configure_chart("Lead lag", mark_type="Text", label="Leadlag line",
                       label_runs=[{"field": "Leadlag line", "fontname": HEAD_FONT, "fontsize": 26, "fontcolor": TEXT}])
    ed.configure_worksheet_style("Lead lag", background_color=CARD, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": "left", "vertical-align": "top"})

    # slim line under the title: one sheet per page, so editing one never changes another
    for name, field in (("Market line", "Market line text"), ("Trend line", "Trend line text")):
        ed.add_worksheet(name)
        ed.configure_chart(name, mark_type="Text", label=field,
                           label_runs=[{"field": field, "fontname": FONT, "fontsize": 12, "fontcolor": TEXT}])
        ed.configure_worksheet_style(name, background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                     hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                     pane_cell_style={"text-align": "left", "vertical-align": "top"})
    # data-as-of label, top right: one sheet per page (1, 2, 4), each with its own second line
    for name, note in (("Chart date", "kworb lags 2-3 days"), ("Chart date 2", "Share counts confirmed songs only"),
                       ("Chart date 4", "Artists as credited on the chart")):
        ed.add_worksheet(name)
        runs = [{"field": "Chart date text", "fontname": FONT, "fontsize": 14, "fontcolor": TEXT}, {"text": "\n"},
                {"text": note, "fontname": FONT, "fontsize": 11, "fontcolor": SECOND}]
        ed.configure_chart(name, mark_type="Text", label="Chart date text", label_runs=runs)
        ed.configure_worksheet_style(name, background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                     hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                     pane_cell_style={"text-align": "right", "vertical-align": "top"})

    # line of the daily verified share; y axis zoomed (stated in the card title), uncollected day bridged
    ed.add_worksheet("Share by day")
    pct = next(c.get("name")[1:-1] for c in ed._datasource.findall("column") if c.get("caption") == "Share pct")  # internal name
    ed.configure_chart("Share by day", mark_type="Line", columns=["DAYTRUNC(Day)"], rows=["SUM(Share pct)"],
                       label="End label",
                       axis_fixed_range={"min": 55, "max": 75, "scope": "rows",
                                         "field": f"[{ed._datasource.get('name')}].[sum:{pct}:qk]"})
    dark(ed, "Share by day",
         axis_style={"per_field": [  # blank axis titles (the card title says it)
             {"field": "SUM(Share pct)", "attr": "title", "value": "", "scope": "rows"},
             {"field": "SUM(Share pct)", "attr": "text-format", "value": '0"%"', "scope": "rows"},
             {"field": "DAYTRUNC(Day)", "attr": "title", "value": "", "scope": "cols"}]},
         pane_mark_style={"mark-color": ACCENT},
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": ACCENT},
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Share by day", "Verified OPM share", "SUM(Share pct)")

    # Page 1 bottom card: neutral line of total daily streams (green is reserved for verified OPM); axis left on Tableau auto-range (no zero forced for a line)
    ed.add_worksheet("Total streams")
    ed.configure_chart("Total streams", mark_type="Line", columns=["DAYTRUNC(Day)"], rows=["SUM(Streams daily M)"],
                       label="End streams label")
    dark(ed, "Total streams",
         axis_style={"per_field": [
             {"field": "SUM(Streams daily M)", "attr": "title", "value": "", "scope": "rows"},
             {"field": "SUM(Streams daily M)", "attr": "text-format", "value": '0"M"', "scope": "rows"},
             {"field": "DAYTRUNC(Day)", "attr": "title", "value": "", "scope": "cols"}]},
         pane_mark_style={"mark-color": NEUTRAL},
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": NEUTRAL},
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Total streams", "Total streams", "SUM(Streams daily M)")

    # Page 2 depth card: verified share per chart-position bucket, bars on a fixed 0 to 1 axis so rows compare; the row header is the text
    ed.add_worksheet("OPM depth")
    ed.configure_chart("OPM depth", mark_type="Bar", rows=["Depth label"], columns=["SUM(Verified Share)"],
                       color_map={}, sort_descending="SUM(Bucket sort)", sort_field="Depth label",
                       axis_fixed_range={"min": 0, "max": 1, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:Verified Share:qk]"})
    dark(ed, "OPM depth", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Depth label", "attr": "width", "value": 270}],
         hdr=[{"field": "Depth label", "attr": "width", "value": 270}],
         pane_mark_style={"mark-color": ACCENT})
    tip(ed, "OPM depth", "Verified share of streams", "Depth label")

    # Page 2 growers card: same pattern as Climbers (placeholder row has Grow Pct 0)
    ed.add_worksheet("Growers")
    top = max(float(pd.read_excel(XLSX, sheet_name="v_verified_growers")["grow_pct"].max()), 1)
    ed.configure_chart("Growers", mark_type="Bar", rows=["Grow track"], columns=["SUM(Grow Pct)"], color="Grow Status",
                       color_map={"Verified OPM": ACCENT}, label="Grow bar text", sort_descending="SUM(Grow Pct)", sort_field="Grow track",
                       axis_fixed_range={"min": 0, "max": top * 3.5,  # label (artist + value) ~165 px of the ~250 px plot "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:Grow Pct:qk]"})
    dark(ed, "Growers", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Grow track", "attr": "width", "value": 170}],
         hdr=[{"field": "Grow track", "attr": "width", "value": 170}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT})
    tip(ed, "Growers", "Songs", "Grow Text")

    # Page 2 ranking card: top 10 verified OPM songs today, one green bar per song (verified only, so one colour); row header = "n  track", label = "artist  ·  PH #r  ·  x.xM" after the bar
    ed.add_worksheet("Verified top")
    vtop = pd.read_excel(XLSX, sheet_name="v_verified_top")["vtop_streams"].max()
    ed.configure_chart("Verified top", mark_type="Bar", rows=["Vtop track"], columns=["SUM(Vtop Streams)"], label="Vtop bar text",
                       sort_descending="SUM(Vtop Streams)", sort_field="Vtop track",
                       axis_fixed_range={"min": 0, "max": float(vtop) * 3.2, "scope": "cols",  # room right of the longest bar for its label
                                         "field": f"[{ed._datasource.get('name')}].[sum:Vtop Streams:qk]"})
    dark(ed, "Verified top", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Vtop track", "attr": "width", "value": 260}],
         hdr=[{"field": "Vtop track", "attr": "width", "value": 260}],
         size="13", pane_mark_style={"mark-color": ACCENT},
         pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT})  # same as Top 10: label after the bar
    tip(ed, "Verified top", "Verified OPM song", "Vtop Text")

    # Page 3 flagged list: same pattern as Climbers; bar = growth score (placeholder row has 0)
    ed.add_worksheet("Flagged list")
    top = float(pd.read_excel(XLSX, sheet_name="v_breakout_top")["flag_bar"].max()) or 1
    ed.configure_chart("Flagged list", mark_type="Bar", rows=["Flag track"], columns=["SUM(Flag Bar)"], color="Flag Status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Flag bar text",
                       sort_descending="SUM(Flag Bar)", sort_field="Flag track",
                       axis_fixed_range={"min": 0, "max": top * 2.5, "scope": "cols",  # full-width card: ~430 px label next to a ~340 px bar in ~850 px
                                         "field": f"[{ed._datasource.get('name')}].[sum:Flag Bar:qk]"})
    dark(ed, "Flagged list", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Flag track", "attr": "width", "value": 300}],
         hdr=[{"field": "Flag track", "attr": "width", "value": 300}],
         size="13", pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT})
    tip(ed, "Flagged list", "Flagged song", "Flag bar text")

    # Page 4: top 10 artists today (bars coloured by artist status), then the picked artist's line and track list
    ed.add_worksheet("Top artists")
    top = int(tops["artist_streams"].max()) or 1
    ed.configure_chart("Top artists", mark_type="Bar", rows=["Artist Name"], columns=["SUM(Artist Streams)"], color="Artist Status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Artist top text",
                       sort_descending="SUM(Artist Streams)", sort_field="Artist Name",
                       axis_fixed_range={"min": 0, "max": top * 2.4, "scope": "cols",  # room right of the bar for "n songs  ·  x.xM"
                                         "field": f"[{ed._datasource.get('name')}].[sum:Artist Streams:qk]"})
    dark(ed, "Top artists", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Artist Name", "attr": "width", "value": 150}],
         hdr=[{"field": "Artist Name", "attr": "width", "value": 150}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT})
    tip(ed, "Top artists", "Artist", "Artist top text")
    ed.add_worksheet("Artist by day")
    ed.configure_chart("Artist by day", mark_type="Line", columns=["DAYTRUNC(Artist day)"], rows=["SUM(Artist streams M)"],
                       filters=[{"column": "Picked artist", "values": [True]}])
    dark(ed, "Artist by day",
         axis_style={"per_field": [
             {"field": "SUM(Artist streams M)", "attr": "title", "value": "", "scope": "rows"},
             {"field": "SUM(Artist streams M)", "attr": "text-format", "value": '0.0"M"', "scope": "rows"},
             {"field": "DAYTRUNC(Artist day)", "attr": "title", "value": "", "scope": "cols"}]},
         pane_mark_style={"mark-color": NEUTRAL, "mark-markers-mode": "all"},  # dots on the line: a single day still shows
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Artist by day", "Streams", "SUM(Artist streams M)")
    ed.add_worksheet("Artist tracks")
    atop = float(pd.read_excel(XLSX, sheet_name="v_artist_tracks").query("source != 'backfill'")["streams"].max()) or 1
    ed.configure_chart("Artist tracks", mark_type="Bar", rows=["Artist track short"], columns=[f"MAX(Streams{A})"], color="Artist track status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Artist track text",
                       sort_descending=f"MAX(Streams{A})", sort_field="Artist track short",
                       filters=[{"column": "Picked artist", "values": [True]}],
                       axis_fixed_range={"min": 0, "max": atop * 3, "scope": "cols",  # fixed (picker changes the data): 3x the biggest track, room for labels
                                         "field": f"[{ed._datasource.get('name')}].[max:Streams{A}:qk]"})
    dark(ed, "Artist tracks", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Artist track short", "attr": "width", "value": 230}],
         hdr=[{"field": "Artist track short", "attr": "width", "value": 230}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT})
    tip(ed, "Artist tracks", "Track", "Artist track text")
    for name, field in (("Artist title 1", "Artist title 1"), ("Artist title 2", "Artist title 2")):  # card titles that follow the picker
        ed.add_worksheet(name)
        ed.configure_chart(name, mark_type="Text", label=field,
                           label_runs=[{"field": field, "fontname": HEAD_FONT, "fontsize": 14, "fontcolor": TEXT}])
        ed.configure_worksheet_style(name, background_color=CARD, hide_axes=True, hide_gridlines=True,
                                     hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                     pane_cell_style={"text-align": "left", "vertical-align": "top"})

    # Page 5: health checks (constant bar coloured by status), rows per run, header text sheets
    ed.add_worksheet("Health checks")
    hbar = next(c.get("name")[1:-1] for c in ed._datasource.findall("column") if c.get("caption") == "Health bar")  # internal name of the calc
    ed.configure_chart("Health checks", mark_type="Circle", rows=["Health Check"], columns=["SUM(Health bar)"], color="Health Status",
                       color_map={"ok": NEUTRAL, "warn": AMBER}, label="Health label",
                       sort_descending="SUM(Health sort)", sort_field="Health Check",
                       axis_fixed_range={"min": 0, "max": 1, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:{hbar}:qk]"})
    dark(ed, "Health checks", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Health Check", "attr": "width", "value": 260}],
         hdr=[{"field": "Health Check", "attr": "width", "value": 260}],
         size="13", pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT})
    tip(ed, "Health checks", "Check", "Health Text")
    ed.add_worksheet("Runs loaded")
    rplot = next(c.get("name")[1:-1] for c in ed._datasource.findall("column") if c.get("caption") == "Rows plot")
    ed.configure_chart("Runs loaded", mark_type="Bar", columns=["Run"], rows=["SUM(Rows plot)"], color="Run status",
                       color_map={"Success": NEUTRAL, "Failed": FAIL}, label="Run label",
                       filters=[{"column": "Recent run", "values": [True]}],
                       axis_fixed_range={"min": 0, "max": rtop * 1.15, "scope": "rows",  # bars start at zero
                                         "field": f"[{ed._datasource.get('name')}].[sum:{rplot}:qk]"})
    dark(ed, "Runs loaded",
         axis_style={"per_field": [{"field": "SUM(Rows plot)", "attr": "title", "value": "", "scope": "rows"},
                                   {"field": "Run", "attr": "title", "value": "", "scope": "cols"}]},
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT},
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Runs loaded", "Run", "Run label")
    for name, field, size, color, align in (("Health line", "Health line", 12, TEXT, "left"), ("Last run", "Last run text", 14, TEXT, "right")):
        ed.add_worksheet(name)
        runs = [{"field": field, "fontname": FONT, "fontsize": size, "fontcolor": color}]
        if name == "Last run":
            runs += [{"text": "\n"}, {"text": "kworb lags 2-3 days", "fontname": FONT, "fontsize": 11, "fontcolor": SECOND}]
        ed.configure_chart(name, mark_type="Text", label=field, label_runs=runs)
        ed.configure_worksheet_style(name, background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                     hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                     pane_cell_style={"text-align": align, "vertical-align": "top"})

    # top 10: horizontal bars, one row per song, green = verified; label = streams + 7-day move; row header widened
    ed.add_worksheet("Top 10")
    ed.configure_chart("Top 10", mark_type="Bar", rows=["Song label"], columns=["SUM(Streams)"], color="OPM status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Bar label",
                       sort_descending="SUM(Streams)", sort_field="Song label",
                       filters=[{"column": "Show in table", "values": [True]}])
    dark(ed, "Top 10", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Song label", "attr": "width", "value": 300}],
         hdr=[{"field": "Song label", "attr": "width", "value": 300}],
         size="13", pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT})
    tip(ed, "Top 10", "Streams", "Streams M")

    # side panels: two-line row label (track over artist), bars coloured by verified status
    for sheet, label, value, text, status in (
            ("Climbers", "Mover track", "Mover Change", "Mover bar text", "Mover Status"),
            ("New songs", "New track", "New Streams", "New bar text", "New Status")):
        ed.add_worksheet(sheet)
        top = int(frames[sheet].iloc[:, 3].max()) or 1
        ed.configure_chart(sheet, mark_type="Bar", rows=[label], columns=[f"SUM({value})"], color=status,
                           color_map={"Verified": ACCENT, "Other": OTHER}, label=text,
                           sort_descending=f"SUM({value})", sort_field=label,
                           # axis max 3.5x the longest bar: bar ~70 px + label ~165 px in the ~250 px plot
                           axis_fixed_range={"min": 0, "max": top * 3.5, "scope": "cols",
                                             "field": f"[{ed._datasource.get('name')}].[sum:{value}:qk]"})
        dark(ed, sheet, hide_axes=True, hide_gridlines=True, hide_zeroline=True,
             cell_formats=[{"field": label, "attr": "width", "value": 170}],
             hdr=[{"field": label, "attr": "width", "value": 170}],
             pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT})
        tip(ed, sheet, "Songs", text)

    text = lambda t, size, color, h=None, font=FONT, **st: {"type": "text", **({"fixed_size": h} if h else {}), "style": st, "runs": [
        {"text": t, "font_size": str(size), "font_color": color, "font_name": font, "font_alignment": "0"}]}  # 0 = left (default 1 centres)
    ws = lambda n, **kw: {"type": "worksheet", "name": n, "show_title": False, "fit": "entire", **kw}
    # Dashboard 1200 x 800. Root padding 8 + every zone margin 4 = 12 px edge and 8 px gutters. Every zone has a fixed
    # pixel size (Tableau ignored weights); sizes include the margin, so heights sum to 800 - 16 and widths to 1200 - 16.
    gap = {"margin": "4"}
    card_style = {"background-color": CARD, "padding": "12", "margin": "4"}
    card = lambda title, sheet, h: {"type": "container", "direction": "vertical", "style": card_style, "fixed_size": h,
                                    "children": [text(title, 14, TEXT, 26, HEAD_FONT), ws(sheet, fixed_size=h - 26 - 32)]}
    run = lambda t, color: {"text": t, "font_size": "12", "font_color": color, "font_name": FONT, "font_alignment": "0"}
    legend = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     ■ Not verified", OTHER),
        run("     ▲▼ rank change vs 7 days ago     NEW = first week on chart", SECOND)]}
    root = lambda *kids: {"type": "container", "direction": "vertical", "style": {"background-color": CANVAS, "padding": "8"},
                          "children": list(kids)}
    header = lambda title, sub, right="Chart date": {"type": "container", "direction": "horizontal", "fixed_size": 64, "style": gap, "children": [
        {"type": "container", "direction": "vertical", "fixed_size": 720, "children": [
            text(title, 26, TEXT, 36, HEAD_FONT), text(sub, 13, SECOND, 20)]},
        ws(right, fixed_size=464)]}
    footer_of = lambda lines: {"type": "container", "direction": "vertical", "fixed_size": 40, "style": gap, "children": [
        text(t, 11, SECOND, 16) for t in lines]}
    footer = footer_of(FOOTER)
    column = lambda w, *kids: {"type": "container", "direction": "vertical", "fixed_size": w, "children": list(kids)}
    body = lambda *cols, h=438: {"type": "container", "direction": "horizontal", "fixed_size": h, "children": list(cols)}
    layout = root(
        header("LSS Song of the Week", "What is the Philippines streaming right now?"),
        ws("Trend line", style=gap, fixed_size=28),
        body(column(734, card("Top 10 today", "Top 10", 438)),
             column(450, card("Biggest climbers (places up, 7 days)", "Climbers", 219),
                    card("New on the chart (bar = daily streams)", "New songs", 219))),
        card("Total daily streams, top 200 (millions)", "Total streams", 190),
        legend, footer)
    ed.add_dashboard("Trending", width=1200, height=800, layout=layout, worksheet_names=[
        "Trend line", "Chart date", "Total streams", "Top 10", "Climbers", "New songs"])
    legend2 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     Verified = Filipino artist or Tagalog lyrics, confirmed", SECOND)]}
    layout2 = root(
        header("OPM Muna!", "How is Filipino music doing on the chart?", "Chart date 2"),
        ws("Market line", style=gap, fixed_size=28),
        body(column(734, card("Verified OPM share of streams by day, % (axis from 55%)", "Share by day", 230),
                    card("Top verified OPM today (bar = daily streams)", "Verified top", 398)),
             column(450, card("Where OPM sits on the chart", "OPM depth", 314),
                    card("Fastest-growing verified OPM (streams, 7 days)", "Growers", 314)), h=628),  # fills 784 like Page 1
        legend2, footer_of(FOOTER2))
    ed.add_dashboard("OPM Muna", width=1200, height=800, layout=layout2, worksheet_names=[
        "Market line", "Chart date 2", "Share by day", "Verified top", "OPM depth", "Growers"])
    legend3 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     ■ Not verified", OTHER),
        run("     growth score = how far this week's streams jump above normal", SECOND)]}
    layout3 = root(
        header("Breakout Watch", "Which songs are taking off this week?", "Flag week"),
        ws("Flags line", style=gap, fixed_size=28),
        body(column(1184, card("Flagged this week (bar = growth score)", "Flagged list", 628)), h=628),
        legend3, footer_of(FOOTER3))
    ed.add_dashboard("Breakouts", width=1200, height=800, layout=layout3, worksheet_names=[
        "Flags line", "Flag week", "Flagged list"])
    legend4 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     ■ Not verified", OTHER),
        run("     left: songs and streams today   ·   bottom right: best rank, peak streams, days on chart", SECOND)]}
    picker = {"type": "paramctrl", "parameter": "Artist pick", "mode": "compact", "caption": "Filter by artist", "fixed_size": 52, "style": gap}
    dcard = lambda title_sheet, sheet, h: {"type": "container", "direction": "vertical", "style": card_style, "fixed_size": h,
                                           "children": [ws(title_sheet, fixed_size=26), ws(sheet, fixed_size=h - 26 - 32)]}
    layout4 = root(
        header("Artist Spotlight", "Who is carrying the charts?", "Chart date 4"),
        text("Pick an artist: their streams by day and every song on the chart", 12, TEXT, 28, **gap),
        body(column(440, card("Trending artists today", "Top artists", 628)),
             column(744, picker, dcard("Artist title 1", "Artist by day", 288), dcard("Artist title 2", "Artist tracks", 288)), h=628),
        legend4, footer_of(FOOTER4))
    ed.add_dashboard("Artists", width=1200, height=800, layout=layout4, worksheet_names=[
        "Chart date 4", "Top artists", "Artist by day", "Artist tracks", "Artist title 1", "Artist title 2"])
    legend5 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ OK", NEUTRAL), run("     ■ Warning", AMBER), run("     ■ Failed run", FAIL)]}
    layout5 = root(
        header("Can I trust this data?", "Health of the daily pipeline behind every page", "Last run"),
        ws("Health line", style=gap, fixed_size=28),
        body(column(1184, card("Health checks", "Health checks", 346),  # 6 rows of 48 px
                    card("Rows loaded per daily run, last 14 runs (red = failed run)", "Runs loaded", 282)), h=628),
        legend5, footer_of(FOOTER5))
    ed.add_dashboard("Pipeline", width=1200, height=800, layout=layout5, worksheet_names=[
        "Last run", "Health line", "Health checks", "Runs loaded"])
    # cwtwb forces a white background on control zones: dark card colour and light title text instead (not seen in Tableau, see design doc)
    for z in ed.root.iter("zone"):
        if z.get("type-v2") == "paramctrl":
            for fmt in z.iter("format"):
                if fmt.get("attr") == "background-color":
                    fmt.set("value", CARD)
            for r in z.iter("run"):
                r.set("fontcolor", TEXT)
                r.set("fontname", FONT)
    TWB.parent.mkdir(exist_ok=True)
    ed.save(TWB)  # runs local XSD validation first; raises TWBValidationError on failure
    res = ed.validate_schema()
    print(res.to_text())
    # short listing for review without opening Tableau
    calcs = [f"{c.get('caption')} = {c.find('calculation').get('formula')}"
             for c in ed._datasource.findall("column") if c.find("calculation") is not None]
    listing = ["Dashboards: " + str(ed.list_dashboards()), "Worksheets: " + ", ".join(ed.list_worksheets()),
               "Calculated fields:"] + calcs
    TWB.with_suffix(".txt").write_text("\n".join(listing) + "\n")
    print("\n".join(listing[:2]))


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    if step == "export":
        print(export_xlsx())
    elif step == "build":
        build()
    else:
        sys.exit("usage: build_workbook.py export|build")
