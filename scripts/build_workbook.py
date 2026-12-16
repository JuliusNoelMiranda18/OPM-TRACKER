"""Build Page 1 (Trending) of the Tableau dashboard as dashboards/opm-tracker.twbx.

Two steps, both run with the cwtwb venv (~/.venvs/cwtwb/bin/python), never the project .venv:
  python scripts/build_workbook.py export   # DB views -> data/cache/tableau_pages_1.xlsx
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
VIEWS = ["v_overview_daily", "v_opm_share"]
TABLES = VIEWS + ["tier_mix"]  # tier_mix is derived from v_overview_daily in xlsx_to_hyper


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
            df.to_excel(xw, sheet_name=v, index=False)
            counts[v] = len(df)
    return counts


def tier_mix(df):
    """Verified vs other song counts in the top 10 / 50 / 200 on the latest chart day.

    df is v_overview_daily. Verified means opm_label = 'opm' and opm_verified (same as the OPM status calc).
    Returns one row per tier and status: chart_date, tier_size, status, songs, share (of the tier), tier_label
    (text on the verified segment only, empty on the other so the label colour fits the green bar).
    """
    import pandas as pd
    last = df[df["date"] == df["latest_chart_date"]]
    ver = (last["opm_label"] == "opm") & last["opm_verified"].astype(bool)
    rows = []
    for n in (10, 50, 200):
        top = last["rank"] <= n
        k, tot = int((top & ver).sum()), int(top.sum())
        rows += [(last["date"].iloc[0], n, "Verified", k, k / tot, f"{k} of {tot} verified"),
                 (last["date"].iloc[0], n, "Other", tot - k, (tot - k) / tot, "")]
    return pd.DataFrame(rows, columns=["chart_date", "tier_size", "status", "songs", "share", "tier_label"])


def xlsx_to_hyper():
    """Write one Hyper table (Extract.<name>) per xlsx sheet plus tier_mix, with real types.

    Datetime columns with no time part become DATE, other datetimes TIMESTAMP; ints BIG_INT,
    floats DOUBLE (NaN -> NULL), bool BOOL, everything else TEXT. Returns the Hyper path.
    """
    import pandas as pd
    from tableauhyperapi import (Connection, CreateMode, HyperProcess, Inserter, SqlType,
                                 TableDefinition, TableName, Telemetry)
    HYPER.unlink(missing_ok=True)
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hp, \
            Connection(hp.endpoint, str(HYPER), CreateMode.CREATE_AND_REPLACE) as conn:
        conn.catalog.create_schema_if_not_exists("Extract")
        frames = {}
        for v in TABLES:
            df = tier_mix(frames["v_overview_daily"]) if v == "tier_mix" else pd.read_excel(XLSX, sheet_name=v)
            frames[v] = df
            if v == "v_opm_share":  # add an all-NULL row for each uncollected day so the line breaks there
                df = df.set_index("date").asfreq("D").reset_index()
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
                elif k == "f":
                    t, f = SqlType.double(), lambda x: None if pd.isna(x) else float(x)
                else:
                    t, f = SqlType.text(), lambda x: None if pd.isna(x) else str(x)
                cols.append(TableDefinition.Column(str(c), t))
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
FONT = "Roboto"
D = "[date (v_opm_share)]"  # the date column of the v_opm_share sheet (the other sheet also has `date`)
FOOTER = ("Source: Spotify Philippines daily chart via kworb, about 2 days late. Verified OPM means a Filipino "
          "artist or Tagalog lyrics, confirmed by hand. The OPM share is a minimum. Dec 7 was not collected.")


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
    f("Previous chart day", f"{{FIXED : MAX(IF {D} < [Latest chart day] AND NOT ISNULL([total_streams]) THEN {D} END)}}", "date")
    f("Chart date text", '"Chart date " + LEFT(DATENAME("month", [Latest chart day]), 3) + " " + '
      'STR(DAY([Latest chart day])) + ", " + STR(YEAR([Latest chart day]))', "string", role="measure")
    f("Share latest", _at("Latest chart day", "verified_opm_share"), "real", default_format="0.0%")
    f("Share previous", _at("Previous chart day", "verified_opm_share"), "real", default_format="0.0%")
    f("Share change text", _delta(" pts", "([Share latest] - [Share previous])",
                                  "STR(ROUND(([Share latest] - [Share previous]) * 100, 1))"), "string", role="measure")
    # big numbers are strings: Tableau ignores a field's number format inside label runs
    f("Share text", 'STR(ROUND([Share latest] * 100, 1)) + "%"', "string", role="measure")
    f("Streams latest", _at("Latest chart day", "total_streams"), "real", default_format='#,##0.0,,"M"')
    f("Streams text", 'STR(ROUND([Streams latest] / 1000000, 1)) + "M"', "string", role="measure")
    f("Streams previous", _at("Previous chart day", "total_streams"), "real")
    f("Streams change text", _delta("%", "([Streams latest] / [Streams previous] - 1)",
                                    "STR(ROUND(([Streams latest] / [Streams previous] - 1) * 100, 1))"), "string", role="measure")
    # week over week: NULL (shown as a note) while the day exactly 7 days earlier is not stored
    f("Streams 7 days earlier", _at("Latest chart day", "total_streams").replace(
        f"{D} = [Latest chart day]", f"{D} = DATEADD('day', -7, [Latest chart day])"), "real")
    f("Week over week growth", "IF [Streams 7 days earlier] > 0 THEN [Streams latest] / [Streams 7 days earlier] - 1 END",
      "real", default_format="0.0%")
    f("Week over week text", 'IF ISNULL([Week over week growth]) THEN "Week over week: not enough days yet" ELSE '
      '"Week over week: " + (IF [Week over week growth] >= 0 THEN "+" ELSE "" END) + '
      'STR(ROUND([Week over week growth] * 100, 1)) + "%" END', "string", role="measure")
    f("Songs latest", _at("Latest chart day", "verified_opm_songs"), "real", default_format="0")
    f("Songs text", "STR([Songs latest])", "string", role="measure")
    f("Songs previous", _at("Previous chart day", "verified_opm_songs"), "real")
    f("Songs change text", _delta("", "([Songs latest] - [Songs previous])",
                                  "STR([Songs latest] - [Songs previous])"), "string", role="measure")
    # trend and table (v_overview_daily)
    f("OPM status", "IF [opm_label] = 'opm' AND [opm_verified] THEN 'Verified' ELSE 'Other' END", "string")
    # line chart: day axis, and a label on the latest day only (MAX over a string keeps the line unbroken)
    f("Day", D, "date", role="dimension")
    f("End label", f"MAX(IF {D} = [Latest chart day] THEN STR(ROUND([verified_opm_share] * 100, 1)) + \"%\" END)",
      "string", role="measure")
    f("Show in table", "[date] = [latest_chart_date] AND [rank] <= 10", "boolean", role="dimension")
    f("Streams", "[streams]", "real", default_format="#,##0")
    f("Song label", 'STR([rank]) + "  " + [track] + "  ·  " + [artist]', "string", role="dimension")
    f("Streams M", 'STR(ROUND(SUM([Streams]) / 1000000, 1)) + "M"', "string", role="measure")
    # tier chart (tier_mix): number shown as "Top 10" so the rows sort 10, 50, 200
    f("Tier", "[tier_size]", "integer", role="dimension", field_type="ordinal", default_format='"Top "0')


def scorecard(ed, sheet, label, value, delta2, color, align="left", big=44, bg=CARD):
    """Add one text-mark worksheet: label, big value, comparison line (delta2 may be None). No chrome."""
    ed.add_worksheet(sheet)
    runs = [{"text": label, "fontname": FONT, "fontsize": 12, "fontcolor": SECOND}, {"text": "\n"}] if label else []
    runs.append({"field": value, "fontname": FONT, "fontsize": big, "fontcolor": color})
    if delta2:
        runs += [{"text": "\n"}, {"field": delta2, "fontname": FONT, "fontsize": 12, "fontcolor": SECOND}]
    ed.configure_chart(sheet, mark_type="Text", label=value, label_runs=runs)
    ed.configure_worksheet_style(sheet, background_color=bg, hide_axes=True, hide_gridlines=True,
                                 hide_zeroline=True, hide_borders=True, hide_band_color=True,
                                 pane_cell_style={"text-align": align, "vertical-align": "top"})


def tip(ed, sheet, name, field):
    """Two-line tooltip: bold name, then the value. No raw field names."""
    ed.configure_custom_tooltip(sheet, [{"text": name, "bold": True, "fontname": FONT}, {"text": "\n"},
                                        {"field": field, "fontname": FONT}])


def dark(ed, sheet, **kw):
    """Style a chart worksheet: card background, grey axis/header text, no borders. kw go to configure_worksheet_style."""
    text = {"color": SECOND, "font-family": FONT, "font-size": "12"}
    ed.configure_worksheet_style(sheet, background_color=CARD, hide_borders=True, hide_col_field_labels=True,
                                 hide_row_field_labels=True, label_formats=[text],
                                 header_formats=[{**text, "color": TEXT}], **kw)


def build():
    """Generate dashboards/opm-tracker.twbx (Hyper extract bundled) from the xlsx and validate it against the Tableau XSD.

    Raises SystemExit if the xlsx is missing or validation fails.
    """
    from cwtwb.twb_editor import TWBEditor
    if not XLSX.exists():
        sys.exit(f"{XLSX} missing: run `export` first")
    ed = TWBEditor("")
    ed.clear_worksheets()
    ed.set_hyper_connection(str(xlsx_to_hyper()), tables=[{"name": v} for v in TABLES],
                            relationships=[{"left": VIEWS[0], "right": VIEWS[1], "keys": [("date", "date")]},
                                           {"left": VIEWS[0], "right": "tier_mix", "keys": [("date", "chart_date")]}])
    add_calcs(ed)

    scorecard(ed, "Verified OPM share", "Verified OPM share of streams, at least", "Share text",
              "Share change text", ACCENT)
    scorecard(ed, "Total streams", "Total streams", "Streams text", "Streams change text", TEXT)
    scorecard(ed, "Verified OPM songs", "Verified OPM songs in the top 200", "Songs text",
              "Songs change text", TEXT)
    scorecard(ed, "Chart date", "", "Chart date text", None, SECOND, align="right", big=14, bg=CANVAS)

    # line of the daily verified share; y axis zoomed (stated in the card title), NULL day = gap
    ed.add_worksheet("Share by day")
    ed.configure_chart("Share by day", mark_type="Line", columns=["DAYTRUNC(Day)"], rows=["SUM(verified_opm_share)"],
                       label="End label",
                       axis_fixed_range={"min": 0.55, "max": 0.75, "scope": "rows",
                                         "field": f"[{ed._datasource.get('name')}].[sum:verified_opm_share:qk]"})
    ed.set_field_format("verified_opm_share", "0%")
    dark(ed, "Share by day",
         axis_style={"per_field": [  # blank axis titles (the card title says it)
             {"field": "SUM(verified_opm_share)", "attr": "title", "value": "", "scope": "rows"},
             {"field": "DAYTRUNC(Day)", "attr": "title", "value": "", "scope": "cols"}]},
         pane_mark_style={"mark-color": ACCENT},
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": ACCENT},
         gridline_style={"rows": {"stroke_color": LINE}})
    tip(ed, "Share by day", "Verified OPM share", "SUM(verified_opm_share)")

    # top 10: horizontal bars, one row per song, green = verified; sorted by streams = chart rank
    ed.add_worksheet("Top 10")
    ed.configure_chart("Top 10", mark_type="Bar", rows=["Song label"], columns=["SUM(Streams)"], color="OPM status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="Streams M",
                       sort_descending="SUM(Streams)", sort_field="Song label",
                       filters=[{"column": "Show in table", "values": [True]}])
    dark(ed, "Top 10", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": TEXT})
    tip(ed, "Top 10", "Streams", "Streams M")

    # tier chart: 100% bars (share sums to 1 per tier), label only on the green segment
    ed.add_worksheet("Tier mix")
    ed.configure_chart("Tier mix", mark_type="Bar", rows=["Tier"], columns=["SUM(share)"], color="status",
                       color_map={"Verified": ACCENT, "Other": OTHER}, label="tier_label",
                       axis_fixed_range={"min": 0, "max": 1, "scope": "cols",
                                         "field": f"[{ed._datasource.get('name')}].[sum:share:qk]"})
    dark(ed, "Tier mix", hide_axes=True, hide_gridlines=True, hide_zeroline=True,
         pane_datalabel_style={"font-family": FONT, "font-size": "12", "color": CANVAS})
    tip(ed, "Tier mix", "Songs", "SUM(songs)")

    text = lambda t, size, color, h=None, **st: {"type": "text", **({"fixed_size": h} if h else {}), "style": st, "runs": [
        {"text": t, "font_size": str(size), "font_color": color, "font_name": FONT}]}
    ws = lambda n, **kw: {"type": "worksheet", "name": n, "show_title": False, **kw}
    card_style = {"background-color": CARD, "padding": "16", "margin": "8"}
    kpi = lambda n: ws(n, style=card_style)
    card = lambda title, sheet, **kw: {"type": "container", "direction": "vertical", "style": card_style, **kw,
                                       "children": [text(title, 14, TEXT, 28), ws(sheet)]}
    layout = {"type": "container", "direction": "vertical", "style": {"background-color": CANVAS, "padding": "16"}, "children": [
        {"type": "container", "direction": "horizontal", "fixed_size": 80, "style": {"padding": "8"}, "children": [
            {"type": "container", "direction": "vertical", "weight": 3, "children": [
                text("Trending", 28, TEXT, 44), text("What is the Philippines streaming right now?", 14, SECOND)]},
            ws("Chart date")]},
        {"type": "container", "direction": "horizontal", "fixed_size": 128, "children": [
            kpi("Verified OPM share"), kpi("Total streams"), kpi("Verified OPM songs")]},
        {"type": "container", "direction": "horizontal", "children": [
            card("Top 10 on the Philippines chart (green = verified OPM)", "Top 10", weight=3),
            {"type": "container", "direction": "vertical", "weight": 2, "children": [
                card("Verified OPM share of streams, by day (axis starts at 55%)", "Share by day"),
                card("Verified OPM by chart tier (green = verified, grey = other)", "Tier mix")]}]},
        text(FOOTER, 11, SECOND, 48, padding="8")]}
    ed.add_dashboard("Trending", width=1200, height=800, layout=layout, worksheet_names=[
        "Verified OPM share", "Total streams", "Verified OPM songs", "Chart date", "Share by day", "Top 10", "Tier mix"])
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
