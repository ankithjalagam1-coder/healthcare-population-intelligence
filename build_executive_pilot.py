"""Build a native Executive Command Center pilot from an existing Tableau package."""
from argparse import ArgumentParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import xml.etree.ElementTree as ET
import json

from redesign_workbook import Workbook, build_pages, NAVY, TEAL, CANVAS, AMBER, BLUE, E, XML

PILOT = "Executive command center"


def add_zone(zones, bounds, **attributes):
    x, y, width, height = bounds
    return E(zones, "zone", {"id": str(len(zones) + 1), "is-floating": "true",
                             "x": str(round(x * 1000)), "y": str(round(y * 1000)),
                             "w": str(round(width * 1000)), "h": str(round(height * 1000)),
                             **attributes})


def text_panel(zones, bounds, lines, background):
    panel = add_zone(zones, bounds, **{"type-v2": "text"})
    formatted = E(panel, "formatted-text")
    for text, size, color, bold in lines:
        run = E(formatted, "run", fontsize=str(size), fontcolor=color,
                **({"bold": "true"} if bold else {}))
        run.text = text
    E(E(panel, "zone-style"), "format", attr="background-color", value=background)


def executive_pilot(book):
    page = book.dashboards[0]
    page.set("name", PILOT)
    book.windows[0].set("name", PILOT)
    zones = page.find("zones")
    for old in list(zones)[1:]:
        zones.remove(old)
    text_panel(zones, (0, 0, 100, 100), [(" ", 9, NAVY, False)], CANVAS)
    text_panel(zones, (0, 0, 100, 12), [
        ("Healthcare Population Intelligence\n", 25, "#FFFFFF", True),
        ("OPERATIONAL PERFORMANCE PLATFORM  /  EXECUTIVE COMMAND CENTER", 10, "#B5E9E4", True)], NAVY)
    text_panel(zones, (2, 13, 96, 9), [
        ("Where should leadership investigate first?\n", 21, NAVY, True),
        ("Day 360 snapshot  ·  500,000 synthetic enrollments  ·  activity uses fully observed 30-day windows", 11, "#475569", False)], CANVAS)

    def sheet(title, bounds):
        node = add_zone(zones, bounds, name=title)
        E(E(node, "zone-style"), "format", attr="background-color", value="#FFFFFF")

    for i, (title, accent) in enumerate(zip(
            ("Enrolled", "Coverage %", "Exceptions", "Programs", "W1 activity", "W6 activity"),
            (BLUE, TEAL, AMBER, BLUE, TEAL, TEAL))):
        x = 2 + 16 * i
        text_panel(zones, (x, 24, 15, 1), [(" ", 6, accent, False)], accent)
        sheet(title, (x, 25, 15, 13))
    sheet("Activity by follow-up window", (2, 40, 58, 34))
    sheet("Eligibility at enrollment", (61, 40, 36, 34))
    text_panel(zones, (2, 76, 31, 21), [
        ("ENGAGEMENT  /  INVESTIGATE\n", 10, TEAL, True),
        ("37.27 pp decline in a fixed cohort\n", 15, NAVY, True),
        ("Compare program and channel segments. The same 250,819 members had six fully observed windows.", 11, NAVY, False)], "#FFFFFF")
    text_panel(zones, (34, 76, 31, 21), [
        ("ELIGIBILITY  /  RECONCILE\n", 10, "#92400E", True),
        ("25,039 coverage exceptions\n", 15, NAVY, True),
        ("Route missing records to the eligibility feed owner. Send date mismatches to the effective-date owner.", 11, NAVY, False)], "#FFFBEB")
    text_panel(zones, (66, 76, 31, 21), [
        ("CLINICAL  /  MEASURE\n", 10, "#5440AB", True),
        ("4.32% qualifying follow-up\n", 15, NAVY, True),
        ("40 of 925 adult baselines in a separate Synthea sample. Improve measurement coverage before evaluating outcomes.", 11, NAVY, False)], "#F5F3FF")
    views = book.windows[0].find("viewpoints")
    for view in list(views):
        if view.get("name") == "Separate Synthea sample · paired yield":
            views.remove(view)



def add_engineering_snapshot(book, evidence_dir):
    run = json.loads((evidence_dir / "run.json").read_text(encoding="utf-8"))
    warehouse = json.loads((evidence_dir / "warehouse_validation.json").read_text(encoding="utf-8"))
    sensitivity = json.loads((evidence_dir / "cohort_comparison_validation.json").read_text(encoding="utf-8"))
    name = "Data quality and engineering"
    page = E(book.dashboards, "dashboard", name=name)
    E(page, "style")
    E(page, "size", {"sizing-mode": "automatic"})
    zones = E(page, "zones")
    E(zones,"zone",{"id":"1","type-v2":"layout-basic","x":"0","y":"0","w":"100000","h":"100000"})
    window = E(book.windows,"window",{"class":"dashboard","name":name,"maximized":"false"})
    E(window,"viewpoints")
    E(window,"active",id="-1")
    E(window,"device-preview")

    def panel(bounds, heading, body, *, heading_size=18, background="#FFFFFF"):
        text_panel(zones, bounds, [(heading+"\n",heading_size,NAVY,True),(body,13,NAVY,False)], background)

    text_panel(zones,(0,0,100,100),[(" ",9,NAVY,False)],CANVAS)
    text_panel(zones,(0,0,100,12),[("Healthcare Population Intelligence\n",25,"#FFFFFF",True),
        ("OPERATIONAL PERFORMANCE PLATFORM  /  DATA QUALITY & ENGINEERING",10,"#B5E9E4",True)],NAVY)
    panel((2,13,96,9),"Can leadership trust these numbers?",
          "Validated synthetic run · Day 360 · SQLite reference reconciled independently with DuckDB/dbt",background=CANVAS)
    test_count = sum(item["status"] == "pass" for item in warehouse["dbt"])
    counts = [(f"{run['events']:,}","Source engagement events"),
              (f"{warehouse['models']['member_windows']:,}","Warehouse member-windows"),
              (f"{warehouse['models']['cohort']:,}","Reconciled cohort groups"),
              (str(sensitivity["validated_cells"]),"Sensitivity cells matched")]
    for i,(value,label) in enumerate(counts):
        panel((2+i*24,24,23,13),value,label,heading_size=24)
    source = warehouse["parquet_rows"]
    panel((2,40,47,29),"From source to dashboard",
          f"01   SOURCE · {source['enrollment']:,} enrollments and {source['eligibility']:,} coverage intervals\n"
          "02   TRANSFORM · Parquet → DuckDB/dbt → cohort aggregates\n"
          f"03   VERIFY · {sum(run['tests'].values())} SQLite checks and {test_count} dbt tests passed\n"
          "04   SERVE · Packaged Tableau Hyper extracts")
    before, after = run["lookup_benchmark"]
    panel((51,40,47,29),"Event lookup benchmark",
          f"{before['median_ms']:,.2f} ms median · sequential scan\n"
          f"{after['median_ms']:.3f} ms median · covering member/date index\n"
          f"{len(after['counts'])} matching query counts. Scope covers local indexed lookups within date ranges, with elapsed times measured on the project machine.")
    panel((2,73,96,22),"What the checks cover",
          "Compare independently produced results at cohort-group grain. Validate unique member-window keys, input counts and coverage classes. "
          "Use fixture checks for enrollment boundaries and clinical pairing. The run is a single validation snapshot. Hosted workflow results await a connected repository.",
          background="#F5F3FF")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engineering", action="store_true")
    args = parser.parse_args()
    if args.baseline.resolve() == args.output.resolve():
        parser.error("The pilot needs its own output path")
    with ZipFile(args.baseline) as baseline:
        model = ET.fromstring(baseline.read(XML))
        book = Workbook(model)
        build_pages(book, baseline)
        executive_pilot(book)
        if args.engineering:
            add_engineering_snapshot(book, args.baseline.parent)
        book.finish()
        with ZipFile(args.output, "w", ZIP_DEFLATED) as output:
            for name in baseline.namelist():
                output.writestr(name, ET.tostring(model, encoding="utf-8", xml_declaration=True)
                                if name == XML else baseline.read(name))
        with ZipFile(args.output) as output:
            if output.testzip() is not None:
                raise ValueError("Pilot package integrity check failed")
            for name in baseline.namelist():
                if name != XML and baseline.read(name) != output.read(name):
                    raise ValueError(f"Packaged source changed: {name}")


if __name__ == "__main__":
    main()
