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
         "v_health_summary", "v_data_health"]  # same names as the Google Sheet tabs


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
           "Verified OPM = Filipino artist or Tagalog lyrics, confirmed by hand. Growth score = how far the week's streams sit above the song's normal."]
A = " (V!Artist!Tracks)"  # suffix Tableau gives the v_artist_tracks columns that v_overview_daily already has (see caption())
FOOTER4 = ["Source: Spotify Philippines chart via kworb, about 2 days late. Daily streams only; Dec 7 not collected.",
           "Artist = the credited name, so collaborations count as their own artist. Verified OPM = Filipino artist or Tagalog lyrics, confirmed by hand."]
AMBER, FAIL = "#F2A93B", "#E4572E"  # Page 5 only: warning amber, failed-run red (green stays "verified OPM")
FOOTER5 = ["Source: the pipeline's own run log and data-quality checks. Every load is validated before it is stored, writes are upserts (safe to repeat),",
           "and Dec 7 was never collected."]
FOOTER = ["Source: Spotify Philippines chart via kworb, about 2 days late. Dec 7 not collected.",
          "Verified OPM = Filipino artist or Tagalog lyrics, confirmed by hand; share is a minimum. Re-entries show no movement."]


def _at(day, measure):
    """Tableau formula: the v_opm_share measure on one chart day, summed (one row per day)."""
    return f"SUM(IF {D} = [{day}] THEN [{measure}] END)"


def _delta(unit, change, fmt):
    """Tableau string formula: signed change vs the previous chart day, or a note when there is none."""
    return (f'IF ISNULL({change}) THEN "No previous day" ELSE '
            f'(IF {change} >= 0 THEN "+" ELSE "" END) + {fmt} + "{unit} vs previous day" END')


def add_calcs(ed):
    """Add the calculated fields: chart days, per-day values, delta texts, WoW growth, OPM status, table filter."""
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
      '"  (" + [Share change text] + ")" END + "   ·   " + [Songs text] + " of the top 200 songs are verified OPM"',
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
    f("Leadlag line", "MAX([Leadlag Text])", "string", role="measure")
    # Page 4 (v_artist_tracks, columns carry the suffix A): the picked artist's daily rows only, no backfill
    f("Picked artist", f"[Artist{A}] = [Artist pick] AND [Source{A}] <> 'backfill'", "boolean", role="dimension")
    f("Artist day", f"[Date{A}]", "date", role="dimension")
    f("Artist streams M", f"[Streams{A}] / 1000000", "real", default_format='0.0"M"')
    f("Artist track status", f"IF [Opm Label{A}] = 'opm' AND [Opm Verified{A}] THEN 'Verified' ELSE 'Other' END", "string", role="dimension")
    f("Artist track text", f'"best #" + STR(MIN([Rank{A}])) + "  ·  peak " + STR(ROUND(MAX([Streams{A}]) / 1000000, 1)) + "M  ·  " + STR(COUNT([Date{A}])) + " days"',
      "string", role="measure")
    # Page 5 (v_health_summary / v_data_health): constant bar, ordered rows, header texts, last-14-runs filter
    f("Health bar", "[Health Order] * 0 + 1", "real")
    f("Health sort", "0 - [Health Order]", "real")
    f("Health line", 'STR(SUM(IF [Health Status] = "ok" THEN 1 ELSE 0 END)) + " of " + STR(COUNT([Health Check])) + " checks OK  ·  " + '
      'STR(SUM(IF [Health Status] = "warn" THEN 1 ELSE 0 END)) + IF SUM(IF [Health Status] = "warn" THEN 1 ELSE 0 END) = 1 THEN " warning" ELSE " warnings" END',
      "string", role="measure")
    f("Last run text", '"Last run: " + LEFT(DATENAME("month", MAX([Run Date])), 3) + " " + STR(DAY(MAX([Run Date])))', "string", role="measure")
    f("Run", '"#" + STR([Run Id])', "string", role="dimension")  # text so bars are discrete; ids stay 2 digits for the last 14 runs
    f("Rows plot", "ZN([Rows Loaded])", "real")  # failed runs have NULL rows: plot 0 so the label "0" still shows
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
                                           {"left": VIEWS[0], "right": "v_data_health", "keys": [("Date", "Run Date")]}])
    arts = pd.read_excel(XLSX, sheet_name="v_artist_tracks")["artist"].dropna().unique()
    tops = pd.read_excel(XLSX, sheet_name="v_top_artists")
    pick = next((a for a, st in zip(tops["artist_name"], tops["artist_status"]) if st == "Verified"), tops["artist_name"].iloc[0])  # top verified artist
    # the picker is a parameter (a dashboard quick filter cannot be shared by two sheets in cwtwb); list = every artist in the data at build time
    ed.add_parameter("Artist pick", datatype="string", default_value=pick, domain_type="list", allowed_values=sorted(arts))
    add_calcs(ed)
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
    ed.add_worksheet("Lead lag")
    ed.configure_chart("Lead lag", mark_type="Text", label="Leadlag line",
                       label_runs=[{"field": "Leadlag line", "fontname": HEAD_FONT, "fontsize": 20, "fontcolor": TEXT}, {"text": "\n\n"},
                                   {"text": "Needs 7 days of history; checks lags of 0 to 7 days.", "fontname": FONT, "fontsize": 12, "fontcolor": SECOND}])
    ed.configure_worksheet_style("Lead lag", background_color=CARD, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": "left", "vertical-align": "top"})

    # slim market line under the title
    ed.add_worksheet("Market line")
    runs = [{"field": "Market line text", "fontname": FONT, "fontsize": 12, "fontcolor": TEXT}]
    ed.configure_chart("Market line", mark_type="Text", label="Market line text", label_runs=runs)
    ed.configure_worksheet_style("Market line", background_color=CANVAS, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": "left", "vertical-align": "top"})
    # data-as-of label, top right
    ed.add_worksheet("Chart date")
    runs = [{"field": "Chart date text", "fontname": FONT, "fontsize": 14, "fontcolor": TEXT}, {"text": "\n"},
            {"text": "Chart runs ~2 days late", "fontname": FONT, "fontsize": 11, "fontcolor": SECOND}]
    ed.configure_chart("Chart date", mark_type="Text", label="Chart date text", label_runs=runs)
    ed.configure_worksheet_style("Chart date", background_color=CANVAS, hide_axes=True, hide_gridlines=True,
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
    ed.configure_chart("Growers", mark_type="Bar", rows=["Grow Label"], columns=["SUM(Grow Pct)"], color="Grow Status",
                       color_map={"Verified OPM": ACCENT}, label="Grow Text", sort_descending="SUM(Grow Pct)", sort_field="Grow Label",
                       axis_fixed_range={"min": 0, "max": top * 3, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:Grow Pct:qk]"})
    dark(ed, "Growers", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Grow Label", "attr": "width", "value": 270}],
         hdr=[{"field": "Grow Label", "attr": "width", "value": 270}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT, "text-align": "left"})
    tip(ed, "Growers", "Songs", "Grow Text")

    # Page 3 flagged list: same pattern as Climbers; bar = growth score (placeholder row has 0)
    ed.add_worksheet("Flagged list")
    top = float(pd.read_excel(XLSX, sheet_name="v_breakout_top")["flag_bar"].max()) or 1
    ed.configure_chart("Flagged list", mark_type="Bar", rows=["Flag Label"], columns=["SUM(Flag Bar)"], color="Flag Status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Flag Text",
                       sort_descending="SUM(Flag Bar)", sort_field="Flag Label",
                       axis_fixed_range={"min": 0, "max": top * 2, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:Flag Bar:qk]"})
    dark(ed, "Flagged list", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Flag Label", "attr": "width", "value": 300}],
         hdr=[{"field": "Flag Label", "attr": "width", "value": 300}],
         size="13", pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT, "text-align": "left"})
    tip(ed, "Flagged list", "Flagged song", "Flag Text")

    # Page 4: top 10 artists today (bars coloured by artist status), then the picked artist's line and track list
    ed.add_worksheet("Top artists")
    top = int(tops["artist_streams"].max()) or 1
    ed.configure_chart("Top artists", mark_type="Bar", rows=["Artist Name"], columns=["SUM(Artist Streams)"], color="Artist Status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Artist Text",
                       sort_descending="SUM(Artist Streams)", sort_field="Artist Name",
                       axis_fixed_range={"min": 0, "max": top * 4, "scope": "cols",  # long label text needs room right of the bar
                                         "field": f"[{ed._datasource.get('name')}].[sum:Artist Streams:qk]"})
    dark(ed, "Top artists", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Artist Name", "attr": "width", "value": 130}],
         hdr=[{"field": "Artist Name", "attr": "width", "value": 130}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT, "text-align": "left"})
    tip(ed, "Top artists", "Artist", "Artist Text")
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
    ed.configure_chart("Artist tracks", mark_type="Bar", rows=[f"Track{A}"], columns=[f"MAX(Streams{A})"], color="Artist track status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Artist track text",
                       sort_descending=f"MAX(Streams{A})", sort_field=f"Track{A}",
                       filters=[{"column": "Picked artist", "values": [True]}],
                       axis_fixed_range={"min": 0, "max": atop * 2, "scope": "cols",  # fixed (picker changes the data): 2x the biggest track, room for labels
                                         "field": f"[{ed._datasource.get('name')}].[max:Streams{A}:qk]"})
    dark(ed, "Artist tracks", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": f"Track{A}", "attr": "width", "value": 220}],
         hdr=[{"field": f"Track{A}", "attr": "width", "value": 220}],
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT, "text-align": "left"})
    tip(ed, "Artist tracks", "Track", "Artist track text")

    # Page 5: health checks (constant bar coloured by status), rows per run, header text sheets
    ed.add_worksheet("Health checks")
    hbar = next(c.get("name")[1:-1] for c in ed._datasource.findall("column") if c.get("caption") == "Health bar")  # internal name of the calc
    ed.configure_chart("Health checks", mark_type="Bar", rows=["Health Check"], columns=["SUM(Health bar)"], color="Health Status",
                       color_map={"ok": NEUTRAL, "warn": AMBER}, label="Health Text",
                       sort_descending="SUM(Health sort)", sort_field="Health Check",
                       axis_fixed_range={"min": 0, "max": 1, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:{hbar}:qk]"})
    dark(ed, "Health checks", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         cell_formats=[{"field": "Health Check", "attr": "width", "value": 210}],
         hdr=[{"field": "Health Check", "attr": "width", "value": 210}],
         size="13", pane_datalabel_style={"font-family": FONT, "font-size": "13", "color": TEXT, "text-align": "left"})
    tip(ed, "Health checks", "Check", "Health Text")
    ed.add_worksheet("Runs loaded")
    rplot = next(c.get("name")[1:-1] for c in ed._datasource.findall("column") if c.get("caption") == "Rows plot")
    rtop = float(pd.read_excel(XLSX, sheet_name="v_data_health").nlargest(14, "run_id")["rows_loaded"].max()) or 1  # last 14 runs only (an old backfill run loaded thousands)
    ed.configure_chart("Runs loaded", mark_type="Bar", columns=["Run"], rows=["SUM(Rows plot)"], color="Run status",
                       color_map={"Success": NEUTRAL, "Failed": FAIL}, label="SUM(Rows plot)",
                       filters=[{"column": "Recent run", "values": [True]}],
                       axis_fixed_range={"min": 0, "max": rtop * 1.15, "scope": "rows",  # bars start at zero
                                         "field": f"[{ed._datasource.get('name')}].[sum:{rplot}:qk]"})
    dark(ed, "Runs loaded",
         axis_style={"per_field": [{"field": "SUM(Rows plot)", "attr": "title", "value": "", "scope": "rows"},
                                   {"field": "Run", "attr": "title", "value": "", "scope": "cols"}]},
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT},
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Runs loaded", "Rows loaded", "SUM(Rows plot)")
    for name, field, size, color, align in (("Health line", "Health line", 12, TEXT, "left"), ("Last run", "Last run text", 14, TEXT, "right")):
        ed.add_worksheet(name)
        runs = [{"field": field, "fontname": FONT, "fontsize": size, "fontcolor": color}]
        if name == "Last run":
            runs += [{"text": "\n"}, {"text": "Chart data runs ~2 days late", "fontname": FONT, "fontsize": 11, "fontcolor": SECOND}]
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
            ("Climbers", "Mover Label", "Mover Change", "Mover Text", "Mover Status"),
            ("New songs", "New Label", "New Streams", "New Text", "New Status")):
        ed.add_worksheet(sheet)
        top = int(frames[sheet].iloc[:, 3].max()) or 1
        ed.configure_chart(sheet, mark_type="Bar", rows=[label], columns=[f"SUM({value})"], color=status,
                           color_map={"Verified": ACCENT, "Other": OTHER}, label=text,
                           sort_descending=f"SUM({value})", sort_field=label,
                           # axis max 3x the longest bar leaves empty room right of every bar for its label
                           axis_fixed_range={"min": 0, "max": top * 3, "scope": "cols",
                                             "field": f"[{ed._datasource.get('name')}].[sum:{value}:qk]"})
        dark(ed, sheet, hide_axes=True, hide_gridlines=True, hide_zeroline=True,
             cell_formats=[{"field": label, "attr": "width", "value": 270}],
             hdr=[{"field": label, "attr": "width", "value": 270}],
             pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT, "text-align": "left"})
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
        ws("Market line", style=gap, fixed_size=28),
        body(column(734, card("Top 10 today", "Top 10", 438)),
             column(450, card("Biggest climbers (places up, 7 days)", "Climbers", 219),
                    card("New on the chart (bar = daily streams)", "New songs", 219))),
        card("Total daily streams, top 200 (millions)", "Total streams", 190),
        legend, footer)
    ed.add_dashboard("Trending", width=1200, height=800, layout=layout, worksheet_names=[
        "Market line", "Chart date", "Total streams", "Top 10", "Climbers", "New songs"])
    legend2 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     Verified = Filipino artist or Tagalog lyrics, confirmed", SECOND)]}
    layout2 = root(
        header("OPM Muna!", "How is Filipino music doing on the chart?"),
        ws("Market line", style=gap, fixed_size=28),
        body(column(734, card("Verified OPM share of streams by day, % (axis from 55%)", "Share by day", 628)),
             column(450, card("Where OPM sits on the chart", "OPM depth", 314),
                    card("Fastest-growing verified OPM (streams, 7 days)", "Growers", 314)), h=628),  # fills 784 like Page 1
        legend2, footer)
    ed.add_dashboard("OPM Muna", width=1200, height=800, layout=layout2, worksheet_names=[
        "Market line", "Chart date", "Share by day", "OPM depth", "Growers"])
    legend3 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     ■ Not verified", OTHER),
        run("     growth score = how far this week's streams jump above normal", SECOND)]}
    static = lambda title, body, h: {"type": "container", "direction": "vertical", "style": card_style, "fixed_size": h, "children": [
        text(title, 14, TEXT, 26, HEAD_FONT), text(body, 13, SECOND, h - 26 - 32)]}
    layout3 = root(
        header("Breakout Watch", "Which songs are taking off this week?", "Flag week"),
        ws("Flags line", style=gap, fixed_size=28),
        body(column(734, card("Flagged this week (bar = growth score)", "Flagged list", 628)),
             column(450, static("Do flags hold up? Still charting after 14 days",
                                "First check Dec 22. A flag counts as holding up if the song is still on the chart 14 days later.", 314),
                    card("Does YouTube lead Spotify?", "Lead lag", 314)), h=628),
        legend3, footer_of(FOOTER3))
    ed.add_dashboard("Breakouts", width=1200, height=800, layout=layout3, worksheet_names=[
        "Flags line", "Flag week", "Flagged list", "Lead lag"])
    legend4 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ Verified OPM", ACCENT), run("     ■ Not verified", OTHER),
        run("     Verified = Filipino artist or Tagalog lyrics, confirmed", SECOND)]}
    picker = {"type": "paramctrl", "parameter": "Artist pick", "mode": "compact", "fixed_size": 50, "style": gap}
    layout4 = root(
        header("Artist Spotlight", "Who is carrying the charts?"),
        text("Pick an artist: their streams by day and every song on the chart", 12, TEXT, 28, **gap),
        body(column(440, card("Top 10 artists by streams today", "Top artists", 628)),
             column(744, picker, card("Streams by day, M", "Artist by day", 290), card("Tracks on the chart", "Artist tracks", 288)), h=628),
        legend4, footer_of(FOOTER4))
    ed.add_dashboard("Artists", width=1200, height=800, layout=layout4, worksheet_names=[
        "Chart date", "Top artists", "Artist by day", "Artist tracks"])
    legend5 = {"type": "text", "fixed_size": 24, "style": gap, "runs": [
        run("■ OK", NEUTRAL), run("     ■ Warning", AMBER), run("     ■ Failed run", FAIL)]}
    layout5 = root(
        header("Can I trust this data?", "Health of the daily pipeline behind every page", "Last run"),
        ws("Health line", style=gap, fixed_size=28),
        body(column(600, card("Health checks", "Health checks", 628)),
             column(584, card("Rows loaded per daily run, last 14 runs (red = failed run)", "Runs loaded", 628)), h=628),
        legend5, footer_of(FOOTER5))
    ed.add_dashboard("Pipeline", width=1200, height=800, layout=layout5, worksheet_names=[
        "Last run", "Health line", "Health checks", "Runs loaded"])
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
