"""Build the stakeholder-facing Tableau workbook using the validated aggregate package."""
import csv
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_DEFLATED, ZipFile

from build_executive_pilot import add_zone, executive_pilot, text_panel
from premium_tableau import enhance
from redesign_workbook import BASELINE, CANVAS, E, NAVY, TEAL, BLUE, PURPLE, AMBER, XML
from redesign_workbook import Workbook, build_pages, calculated, ET

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "build/Healthcare_Population_Intelligence.twbx"

LABELS = {
    "Executive command center": "Overview",
    "Enrollment and eligibility": "Enrollment",
    "Member engagement": "Engagement",
    "Clinical availability": "Clinical",
    "Cohort sensitivity": "Explore",
}

PAGE_COPY = {
    "Enrollment": (
        "Where do enrollment records need attention?",
        "Synthetic operational enrollments · Coverage is checked on the date a member enrolls",
        "Missing record → review the eligibility feed. Outside coverage dates → verify effective dates.",
    ),
    "Engagement": (
        "Which groups should we investigate first?",
        "Synthetic operational members · Day 360 · Each follow-up window lasts 30 days",
        "Select a program bar to focus this page. Choose All in the program menu to reset. White cells mean the window was incomplete or outside the selected group.",
    ),
    "Clinical": (
        "Do we have enough measurements to evaluate outcomes?",
        "Separate Synthea sample · Follow-up weight measured 90–180 days after the adult baseline",
        "Only 40 of 925 adults with a baseline had a qualifying second weight. Median change was 0.0 kg among the 40. Improve follow-up measurement before drawing broader conclusions.",
    ),
    "Explore": (
        "Does the engagement decline depend on how we count?",
        "Synthetic operational members · Compare selected rules with everyone who had enough time to be observed",
        "All mature includes everyone with enough time in each window. Six full windows follows the same members across all 180 days. Covered at entry adds the coverage requirement to All mature.",
    ),
}


def move(zone, x, y, w, h):
    zone.attrib.update({key: str(round(value * 1000)) for key, value in zip("xywh", (x, y, w, h))})


def explore_charts(book, page, window):
    selection = "Selected population activity"
    reference = "All mature reference activity"
    comparison = book.sheet("Selected rule vs. all mature", "sensitivity", "selected_rate",
                            secondary="reference_rate", dimension="age", mark="Line",
                            details=("scenario_active", "scenario_seen"), parameterized=True)
    panes = book.sheets.find(f"./worksheet[@name='{comparison}']/table/panes")
    panes[1].find("mark").set("class", "Circle")
    ref_style = panes[1].find("./style/style-rule")
    E(ref_style, "format", attr="size", value="0.6")
    for zone in list(page.find("zones")):
        if zone.get("name") in (selection, reference):
            page.find("zones").remove(zone)
    for entry in list(window.find("viewpoints")):
        if entry.get("name") in (selection, reference):
            window.find("viewpoints").remove(entry)
    for index, zone in enumerate(page.find("zones"), 1):
        zone.set("id", str(index))
    append_chart(book, page, window, comparison, (2,50,49,36))
    title(book.sheets.find(f"./worksheet[@name='{comparison}']"),
          "Selected rule (line) and all mature (points)")


def set_background(zone, color):
    style = zone.find("zone-style")
    if style is None:
        style = E(zone, "zone-style")
    style.clear()
    E(style, "format", attr="background-color", value=color)


def title(sheet, display):
    layout = ET.Element("layout-options")
    formatted = E(E(layout, "title"), "formatted-text")
    E(formatted, "run", fontsize="13", fontcolor=NAVY, bold="true").text = display
    sheet.insert(0, layout)


def relabel(book, names):
    for old, new in names.items():
        worksheet = book.sheets.find(f"./worksheet[@name='{old}']")
        title(worksheet, new)


def format_page(page, label, book):
    zones = page.find("zones")
    shade = "#FFF7E5" if label == "Enrollment" else "#F1EDFF" if label == "Clinical" else "#DDF4F3"
    content = [node for node in list(zones)[1:] if node.get("name") or node.get("type-v2") == "paramctrl"]
    for node in list(zones)[1:]:
        zones.remove(node)
    text_panel(zones, (0, 0, 100, 100), [(" ", 8, NAVY, False)], CANVAS)
    text_panel(zones, (0, 0, 100, 12), [
        ("Healthcare Population Intelligence\n", 24, "#FFFFFF", True),
        (f"OPERATIONAL PERFORMANCE PLATFORM  /  {label.upper()}", 10, "#B5E9E4", True)], NAVY)
    question, scope, insight = PAGE_COPY[label]
    text_panel(zones, (2, 13, 96, 9), [(question+"\n", 20, NAVY, True), (scope, 11, "#475569", False)], CANVAS)
    text_panel(zones, (2, 90, 96, 8), [(insight, 12, NAVY, False)], shade)
    for node in content:
        node.set("id", str(len(zones) + 1))
        zones.append(node)
        if node.get("name"):
            set_background(node, "#FFFFFF")
    cards = [n for n in content if n.get("name") and int(n.get("h")) == 17000]
    for i, node in enumerate(cards):
        x = int(node.get("x")) / 1000
        y = int(node.get("y")) / 1000 + 1
        width = int(node.get("w")) / 1000
        move(node, x, y + 1, width, 13)
        accent = (BLUE, TEAL, AMBER, PURPLE)[i % 4]
        text_panel(zones,(x,y,width,1),[(" ",6,accent,False)],accent)


def append_chart(book, page, window, title_name, bounds):
    node = add_zone(page.find("zones"), bounds, name=title_name)
    set_background(node, "#FFFFFF")
    E(E(window.find("viewpoints"),"viewpoint",name=title_name),"zoom",type="entire-view")


def program_action(model, worksheet):
    actions = ET.Element("actions")
    model.insert(list(model).index(model.find("worksheets")), actions)
    action = E(actions, "edit-parameter-action", caption="Focus engagement by program",
               name="[Action2_1FC5F5978A0D491CA72C6091AEEAF57F]")
    E(action, "activation", type="on-select")
    E(action, "source", dashboard="Engagement", type="sheet", worksheet=worksheet)
    E(action, "agg-type", type="attr")
    E(action, "clear-option", type="do-nothing", value="s:LROOT:")
    params = E(action, "params")
    E(params, "param", name="source-field", value="[cohort].[none:program:nk]")
    E(params, "param", name="target-parameter", value="[Parameters].[Engagement program]")


def enrollment_charts(book, page, window):
    old = "Coverage exceptions to investigate"
    table = book.sheets.find(f"./worksheet[@name='{old}']/table")
    view = table.find("view")
    filt = ET.Element("filter", {"class":"categorical","column":"[eligibility].[none:coverage:nk]"})
    categories = E(filt, "groupfilter", function="union")
    for status in ("no record", "outside interval"):
        E(categories, "groupfilter", function="member", level="[none:coverage:nk]", member=f'"{status}"')
    view.insert(list(view).index(view.find("aggregation")),filt)
    # Rotate the exception view so small counts can be compared without sharing the coverage scale.
    rows, cols = table.find("rows"), table.find("cols")
    rows.text, cols.text = cols.text, rows.text

    source = book.sources["eligibility"]
    selected = '([Parameters].[Coverage program]="All" OR [program]=[Parameters].[Coverage program])'
    share = calculated(source, "program_mix_share", "Share of selected enrollments",
        f"SUM(IF {selected} THEN [enrollments] END) / "
        f"MIN({{ FIXED : SUM(IF {selected} THEN [enrollments] END) }})",
        number_format="p0.00%")
    composition = book.sheet("Coverage mix by selected program", "eligibility", share, dimension="coverage",
                             parameterized=True)
    mix = book.sheets.find(f"./worksheet[@name='{composition}']/table")
    category = mix.find("cols").text
    measure = mix.find("rows").text
    mix.find("rows").text = None
    mix.find("cols").text = measure
    E(mix.find("./panes/pane/encodings"), "color", column=category)
    chart1, chart2 = (page.find(f"./zones/zone[@name='{item}']") for item in ("Coverage status counts",old))
    chart1.set("name", composition)
    window.find("./viewpoints/viewpoint[@name='Coverage status counts']").set("name", composition)
    move(chart1,2,49,36,37)
    move(chart2,40,49,58,37)


def clinical_charts(book, page, window, report_dir):
    zones = page.find("zones")
    stages = ("All patients","Adult baseline","Paired")
    for node in list(zones):
        if node.get("name") in stages:
            zones.remove(node)
    # Preserve IDs already allocated to the remaining floating zones.
    for index,node in enumerate(zones,1):
        node.set("id",str(index))
    for node in list(window.find("viewpoints")):
        if node.get("name") in stages:
            window.find("viewpoints").remove(node)
    with (report_dir/"clinical_windows.csv").open(newline="") as src:
        primary, wider = list(csv.DictReader(src))
    patient_count = json.loads((report_dir/"clinical.json").read_text())["patients"]
    for index, (name, count, color) in enumerate((
            ("Synthetic patients",patient_count,BLUE),("Adults with a baseline",int(primary["baselines"]),TEAL),
            ("Adults with a paired weight",int(primary["paired"]),PURPLE))):
        top=46+index*9
        text_panel(zones,(2,top,40,4),[(f"{name}  ·  {count:,}",12,NAVY,True)],CANVAS)
        text_panel(zones,(2,top+4,38 * count / patient_count,3),[(" ",8,NAVY,False)],color)
    text_panel(zones,(2,75,40,12),[
        ("Longer follow-up window\n",14,NAVY,True),
        (f"90–365 days · {int(wider['paired']):,} of {int(wider['baselines']):,} adults "
         f"({int(wider['paired']) / int(wider['baselines']):.2%}) had a paired weight.",11,NAVY,False)],"#FFFFFF")
    move(page.find("./zones/zone[@name='Paired weight change']"),44,43,54,43)


def configure(book):
    executive_pilot(book)
    pairs = {}
    for page in book.dashboards:
        original = page.get("name")
        label = LABELS[original]
        window = book.windows.find(f"./window[@name='{original}']")
        page.set("name",label)
        window.set("name",label)
        pairs[label] = page,window
        if label != "Overview":
            format_page(page,label,book)
    enrollment_charts(book,*pairs["Enrollment"])
    clinical_charts(book,*pairs["Clinical"],ROOT/"build")
    explore_charts(book, *pairs["Explore"])

    engagement,eng_window = pairs["Engagement"]
    text_panel(engagement.find("zones"), (2, 86.6, 54, 3), [
        ("Activity share    Lower  ", 10, NAVY, False), ("■ ", 11, "#AEDCD4", True),
        ("■ ", 11, "#5DA9BA", True), ("■ ", 11, "#2D5D81", True),
        (" Higher    |    White = unavailable", 10, NAVY, False)], "#FFFFFF")
    rate = calculated(book.sources["cohort"],"program_w6","Activity in window 6",
        "SUM(IF [age]=5 THEN [active_members] END)/SUM(IF [age]=5 THEN [mature_members] END)",number_format="p0.00%")
    priority = book.sheet("Program comparison at window 6","cohort",rate,dimension="program",label=True,color=BLUE)
    program_action(book.model, priority)
    move(engagement.find("./zones/zone[@name='Weighted activity trajectory']"),58,48,40,13)
    move(engagement.find("./zones/zone[@name='Sixth-window activity by channel']"),58,62,40,12)
    move(engagement.find("./zones/zone[@name='Cohort activity · light to dark = lower to higher']"),2,48,54,39)
    append_chart(book,engagement,eng_window,priority,(58,75,40,13))

    relabel(book,{
        "Enrolled":"Total enrollments","Coverage %":"Covered at enrollment","Exceptions":"Coverage exceptions",
        "W1 activity":"First-window activity","W6 activity":"Sixth-window activity",
        "W1 active share":"First-window activity","W1 active members":"Active members · first window",
        "W1 fully observed":"Enough follow-up time · first window","Date issues":"Outside coverage dates",
        "Coverage mix by selected program":"Coverage composition · selected program",
        "Coverage exceptions to investigate":"Which exceptions need action?",
        "Cohort activity · light to dark = lower to higher":"Activity by entry cohort · darker means higher",
        "Weighted activity trajectory":"Activity across follow-up windows",
        "Sixth-window activity by channel":"Channel comparison · sixth window",
        "Program comparison at window 6":"Program comparison · sixth window (all segments)",
        "Follow-up yield":"Qualifying follow-up","Paired weight change":"Weight change among the 40 measured adults",
        "W1 activity rate":"First-window activity","W6 activity rate":"Sixth-window activity",
        "Change (pp)":"Change · percentage points","Fully observed · W6":"Enough follow-up · sixth window",
        "Observed":"Enough time","Rate":"Activity share",
    })
    for key,name in (("program","Program"),("channel","Enrollment channel"),("entry_period","Entry cohort"),("age","Follow-up window (0 = first)")):
        book.sources["cohort"].find(f"./column[@name='[{key}]']").set("caption",name)
    for item in ("Reporting day","Cohort rule"):
        caption = "Reporting cutoff" if item == "Reporting day" else "Who to compare"
        book.params.find(f"./column[@name='[{item}]']").set("caption", caption)
        for dependency in book.sheets.findall(f".//datasource-dependencies[@datasource='Parameters']/column[@name='[{item}]']"):
            dependency.set("caption", caption)
    enhance(book, pairs, ROOT / "build", move, append_chart, title)


def main():
    temp = OUTPUT.with_suffix(".tmp")
    with ZipFile(BASELINE) as source:
        model = ET.fromstring(source.read(XML))
        manifest = ET.Element("document-format-change-manifest")
        for feature in ("BasicButtonObject", "BasicButtonObjectTextSupport", "ParameterAction",
                        "ParameterActionClearSelection",
                        "SheetIdentifierTracking", "WindowsPersistSimpleIdentifiers"):
            E(manifest, feature)
        model.insert(0, manifest)
        book = Workbook(model)
        build_pages(book, source)
        configure(book)
        book.finish()
        for window in book.windows.findall("./window[@class='worksheet']"):
            window.set("hidden", "true")
        for group, kind in ((book.sheets, "worksheet"), (book.windows, "window")):
            for item in group:
                if item.find("simple-id") is None:
                    key = f"healthcare-{kind}/{item.get('name')}"
                    E(item, "simple-id", uuid="{" + str(uuid5(NAMESPACE_URL, key)).upper() + "}")
        with ZipFile(temp,"w",ZIP_DEFLATED) as out:
            for name in source.namelist():
                out.writestr(name,ET.tostring(model,encoding="utf-8",xml_declaration=True)
                             if name == XML else source.read(name))
        with ZipFile(temp) as out:
            if out.testzip() or any(out.read(name)!=source.read(name) for name in source.namelist() if name != XML):
                raise ValueError("Packaged data did not match baseline")
    temp.replace(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()
