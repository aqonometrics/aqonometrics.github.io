#!/usr/bin/env python3
"""Turn my Greater White-fronted Goose observation log (xlsx) into data/goose_watch.json.

Only public fields are copied: date, start time, duration, count, site name,
behaviour and whether the record is mine or another observer's. Coordinates,
notes and other people's names stay in the spreadsheet. Records marked
"Unverified report" are left out.

Usage:
  python3 tools/goose_watch.py "GWFG observation log.xlsx"
  python3 tools/goose_watch.py "GWFG observation log.xlsx" --departed 2027-02-20   # once they have gone
  python3 build.py
"""
import argparse, datetime, json, pathlib
from openpyxl import load_workbook

ROOT = pathlib.Path(__file__).resolve().parent.parent

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--departed", help="Date the geese are judged to have left (YYYY-MM-DD)")
    a = ap.parse_args()

    ws = load_workbook(a.xlsx, data_only=True)["Observations"]
    head = [c.value for c in ws[1]]
    col = {h: i for i, h in enumerate(head) if h}
    need = ["Date", "Start time", "Duration (min)", "Individuals (0–5)", "Site / general location",
            "Behaviour", "Observer type", "Verification"]
    missing = [h for h in need if h not in col]
    if missing:
        raise SystemExit(f"Columns not found in the Observations sheet: {missing}")

    visits = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        d = row[col["Date"]]
        if d is None:
            continue
        if (row[col["Verification"]] or "").strip() == "Unverified report":
            continue
        if isinstance(d, datetime.datetime):
            d = d.date()
        t = row[col["Start time"]]
        n = row[col["Individuals (0–5)"]]
        visits.append({
            "date": d.isoformat(),
            "time": t.strftime("%H:%M") if isinstance(t, datetime.time) else None,
            "minutes": row[col["Duration (min)"]],
            "count": int(n) if n is not None else None,
            "site": row[col["Site / general location"]] or "",
            "behaviour": row[col["Behaviour"]] or "",
            "by": "Afiq" if row[col["Observer type"]] == "Personal" else "Another birder",
        })
    visits.sort(key=lambda v: (v["date"], v["time"] or ""))
    out = {"updated": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat(), "departed": a.departed, "visits": visits}
    path = ROOT / "data" / "goose_watch.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {len(visits)} records to {path.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
