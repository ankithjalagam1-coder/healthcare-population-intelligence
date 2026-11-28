"""Build the approved Tableau presentation using the validated workbook extracts."""
import copy
import csv
import io
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from make_workbook import ROOT, add_parameters

E = ET.SubElement
NAVY = "#13243E"
TEAL = "#0D9488"
BLUE = "#2563EB"
PURPLE = "#6954DC"
AMBER = "#D97706"
CANVAS = "#EEF2F7"
SLATE = "#475569"
BUILD = ROOT / "build"
BASELINE = BUILD / "Population_Intelligence_Baseline.twbx"
OUTPUT = BUILD / "Population_Intelligence.twbx"
XML = "Population Intelligence.twb"


def calculated(source, name, caption, formula, datatype="real", number_format=None):
    field = ET.Element("column", name=f"[{name}]", caption=caption, role="measure",
                       datatype=datatype, type="quantitative")
    if number_format:
        field.set("default-format", number_format)
    E(field, "calculation", {"class": "tableau", "formula": formula})
    source.insert(list(source).index(source.find("extract")), field)
    return name


def parameter(source, name, options):
    values = ['"' + v + '"' for v in options]
    field = E(source, "column", {"caption": name, "name": f"[{name}]", "datatype": "string",
                                "role": "measure", "type": "nominal", "param-domain-type": "list",
                                "value": values[0]})
    E(field, "calculation", {"class": "tableau", "formula": values[0]})
    members = E(field, "members")
    for val in values:
        E(members, "member", value=val)


class Workbook:
    def __init__(self, model):
        self.model = model
        self.sources = {node.get("name"): node for node in model.find("datasources")}
        self.params = self.sources["Parameters"]
        self.sheets = model.find("worksheets")
        self.dashboards = model.find("dashboards")
        self.windows = model.find("windows")
        self.sheets.clear()
        self.dashboards.clear()
        self.windows.clear()
        self.windows.set("source-height", "800")
        self.worksheet_windows = []

    def sheet(self, title, source, measure, *, dimension=None, row_dimension=None,
              mark="Bar", color=TEAL, label=False, details=(), aggregate=True,
              parameterized=False, secondary=None):
        ws = E(self.sheets, "worksheet", name=title)
        table = E(ws, "table")
        view = E(table, "view")
        refs = E(view, "datasources")
        E(refs, "datasource", name=source)
        if parameterized:
            add_parameters(view, refs, self.params)
        deps = E(view, "datasource-dependencies", datasource=source)
        for field in self.sources[source].findall("column"):
            deps.append(copy.deepcopy(field))
        instances = {}

        def ref(field, derivation):
            if (field, derivation) not in instances:
                prefix, kind, typ = {"None": ("none", "nk", "nominal"),
                                     "Sum": ("sum", "qk", "quantitative"),
                                     "User": ("usr", "qk", "quantitative")}[derivation]
                token = f"[{prefix}:{field}:{kind}]"
                E(deps, "column-instance", {"column": f"[{field}]", "derivation": derivation,
                                             "name": token, "pivot": "key", "type": typ})
                instances[field, derivation] = f"[{source}].{token}"
            return instances[field, derivation]

        measure_ref = ref(measure, "User" if aggregate else "Sum")
        dimension_ref = ref(dimension, "None") if dimension else None
        row_ref = ref(row_dimension, "None") if row_dimension else None
        second_ref = ref(secondary, "User") if secondary else None
        detail_refs = [ref(field, "User") for field in details]
        E(view, "aggregation", value="true")
        style = E(table, "style")
        for element in ("gridline", "zeroline"):
            E(E(style, "style-rule", element=element), "format", attr="stroke-size", value="0")
        panes = E(table, "panes")
        for index, value, mark_color in [(1, measure_ref, color)] + ([(2, second_ref, PURPLE)] if second_ref else []):
            pane = E(panes, "pane", {"id": str(index), "selection-relaxation-option": "selection-relaxation-allow"})
            if second_ref:
                pane.set("y-axis-name", value)
            E(E(pane, "view"), "breakdown", value="auto")
            E(pane, "mark", {"class": mark})
            encodings = E(pane, "encodings")
            if mark in ("Text", "Square"):
                E(encodings, "text", column=value)
            if mark == "Square":
                E(encodings, "color", column=value)
            for fld in detail_refs:
                E(encodings, "lod", column=fld)
            styles = E(pane, "style")
            rule = E(styles, "style-rule", element="mark")
            E(rule, "format", attr="color", value=mark_color)
            if label:
                E(rule, "format", attr="mark-labels-show", value="true")
            if mark == "Text":
                E(rule, "format", attr="font-size", value="20" if not dimension and not row_dimension else "10")
        rows = E(table, "rows")
        cols = E(table, "cols")
        if mark in ("Text", "Square"):
            rows.text = row_ref
        else:
            rows.text = f"({measure_ref} + {second_ref})" if second_ref else measure_ref
        cols.text = dimension_ref
        if title in self.worksheet_windows:
            raise ValueError(f"Duplicate Tableau sheet name: {title}")
        self.worksheet_windows.append(title)
        return title

    def page(self, name, heading, context, cards, charts, insight, *, params=(), parameterized=False):
        dash = E(self.dashboards, "dashboard", name=name)
        style = E(dash, "style")
        E(E(style, "style-rule", element="dashboard"), "format", attr="background-color", value=CANVAS)
        E(dash, "size", {"sizing-mode": "automatic"})
        refs = E(dash, "datasources")
        for source in self.sources:
            if source != "Parameters":
                E(refs, "datasource", name=source)
        if parameterized:
            add_parameters(dash, refs, self.params)
        window = E(self.windows, "window", {"class": "dashboard", "name": name,
                                           "maximized": "true" if len(self.dashboards) == 1 else "false"})
        views = E(window, "viewpoints")
        E(window, "active", id="-1")
        E(window, "device-preview")
        zones = E(dash, "zones")
        E(zones, "zone", {"id": "1", "type-v2": "layout-basic", "x": "0", "y": "0", "w": "100000", "h": "100000"})

        def zone(x, y, width, height, **attributes):
            return E(zones, "zone", {"id": str(len(zones)+1), "is-floating": "true",
                                     "x": str(round(x*1000)), "y": str(round(y*1000)),
                                     "w": str(round(width*1000)), "h": str(round(height*1000)), **attributes})

        def text(msg, x, y, w, h, size, color=NAVY, bold=False, background=None):
            target = zone(x,y,w,h, **{"type-v2":"text"})
            run = E(E(target,"formatted-text"),"run",fontsize=str(size),fontcolor=color,
                    **({"bold":"true"} if bold else {}))
            run.text = msg
            if background:
                E(E(target,"zone-style"),"format",attr="background-color",value=background)

        def visualization(title,x,y,w,h):
            panel = zone(x,y,w,h,name=title)
            appearance = E(panel,"zone-style")
            E(appearance,"format",attr="background-color",value="#FFFFFF")
            E(E(views,"viewpoint",name=title),"zoom",type="entire-view")

        text("Healthcare Population Intelligence",1,1,98,6,19,"#FFFFFF",True,NAVY)
        text("Enrollment, Engagement, Clinical Data Availability & Operational Analytics",1,7,98,4.5,10,"#D9E7F3",False,NAVY)
        text(heading,2,12.5,96,6,19,NAVY,True)
        text(context,2,19,96,4.5,10,SLATE)
        y = 23.5
        if params:
            width = min(34,96/len(params))
            for i, label in enumerate(params):
                zone(2+i*width,y,width-1,8,**{"type-v2":"paramctrl","mode":"compact","param":f"[Parameters].[{label}]"})
            y += 8.5
        w = 96/len(cards)
        for i, title in enumerate(cards):
            visualization(title,2+i*w,y,w-0.9,17)
        for title,x,top,width,height in charts:
            visualization(title,x,top,width,height)
        text(insight,2,88,96,10,11,NAVY,False,"#FFF3D9")

    def finish(self):
        for title in self.worksheet_windows:
            window = E(self.windows,"window",{"class":"worksheet","name":title})
            cards = E(window,"cards")
            left = E(E(cards,"edge",name="left"),"strip",size="160")
            for kind in ("pages","filters","marks"):
                E(left,"card",type=kind)
            top = E(cards,"edge",name="top")
            for kind in ("columns","rows","title"):
                E(E(top,"strip",size="2147483647"),"card",type=kind)


def build_pages(book, package):
    cohort = book.sources["cohort"]
    eligibility = book.sources["eligibility"]
    clinical = book.sources["clinical_ascertainment"]
    scenario = book.sources["sensitivity"]
    records = list(csv.DictReader(io.StringIO(package.read("Data/cohort.csv").decode())))
    for name, field in (("Engagement program", "program"), ("Enrollment channel", "channel"),
                        ("Entry cohort", "entry_period"), ("Coverage program", "program")):
        options = sorted({r[field] for r in records}, key=int if field == "entry_period" else None)
        parameter(book.params, name, ["All", *options])
    for source in (cohort, scenario):
        source.find("column[@name='[age]']").set("caption", "30-day window (0 = first)")
    pct = "p0.00%"
    count = "n#,##0"
    def metric(source, key, title, formula, fmt=count):
        return calculated(source, key, title, formula, number_format=fmt)

    def cards(source, specs, *, parameterized=False):
        return [book.sheet(title, source, key, mark="Text", color=NAVY, parameterized=parameterized)
                for title, key in specs]

    def age_rate(source, age, numer, denom, key, title, extra=""):
        cond = f"[age]={age}" + extra
        return metric(source,key,title,
                      f"SUM(IF {cond} THEN [{numer}] END) / SUM(IF {cond} THEN [{denom}] END)", pct)

    first = age_rate(cohort,0,"active_members","mature_members","all_first","First-window rate")
    sixth = age_rate(cohort,5,"active_members","mature_members","all_sixth","Sixth-window rate")
    enrolled = metric(eligibility,"total_enrolled","Enrollments","SUM([enrollments])")
    covered = metric(eligibility,"covered_ratio","Coverage at entry",
                     'SUM(IF [coverage]="covered" THEN [enrollments] END)/SUM([enrollments])',pct)
    exceptions = metric(eligibility,"exceptions","Coverage discrepancies",
                        'SUM(IF [coverage]<>"covered" THEN [enrollments] END)')
    programs = metric(eligibility,"program_count","Programs","COUNTD([program])")
    patient_total = metric(clinical,"clinical_total","Synthetic patients","SUM([patients])")
    adult = metric(clinical,"adult_count","Adult baselines",
                   'SUM(IF [status]<>"No adult baseline" THEN [patients] END)')
    pair = metric(clinical,"paired_count","Qualifying pairs",
                  'SUM(IF [status]="Paired at 90-180 days" THEN [patients] END)')
    yield_rate = metric(clinical,"paired_yield","Qualifying follow-up yield","[paired_count]/[adult_count]",pct)
    overview = cards("eligibility",[("Enrolled",enrolled),("Coverage %",covered),
                                    ("Exceptions",exceptions),("Programs",programs)])
    overview += cards("cohort",[("W1 activity",first),("W6 activity",sixth)])
    o_trend = book.sheet("Activity by follow-up window","cohort","activity_rate",dimension="age",mark="Line",label=True)
    o_cover = book.sheet("Eligibility at enrollment","eligibility","enrollments",dimension="coverage",color=BLUE,
                         aggregate=False,label=True)
    o_clinical = cards("clinical_ascertainment",[("Separate Synthea sample · paired yield",yield_rate)])[0]
    book.page("Executive overview","Executive overview",
              "Synthetic operations · day 360 · activity includes each fully observed window · clinical KPI uses Synthea adult baselines",
              overview,[(o_trend,2,42,50,42),(o_cover,53,42,45,27),(o_clinical,53,71,45,13)],
              "Investigate declining engagement by program and channel. Route missing coverage to the feed owner and date mismatches to the effective-date owner.")

    select = ('([Parameters].[Engagement program]="All" OR [program]=[Parameters].[Engagement program]) AND '
              '([Parameters].[Enrollment channel]="All" OR [channel]=[Parameters].[Enrollment channel]) AND '
              '([Parameters].[Entry cohort]="All" OR STR([entry_period])=[Parameters].[Entry cohort])')
    for key, title, raw in (("eng_active","Active members","active_members"),("eng_seen","Fully observed members","mature_members")):
        metric(cohort,key,title,f"SUM(IF {select} THEN [{raw}] END)")
    eng_rate = metric(cohort,"eng_rate","Activity rate","[eng_active]/[eng_seen]",pct)
    eng_first = age_rate(cohort,0,"active_members","mature_members","eng_first","First-window activity",f" AND {select}")
    for key, caption, raw in (("eng_first_active","W1 active members","active_members"),("eng_first_seen","W1 fully observed","mature_members")):
        metric(cohort,key,caption,f"SUM(IF [age]=0 AND {select} THEN [{raw}] END)")
    eng_cards = cards("cohort",[("W1 active share",eng_first),("W1 active members","eng_first_active"),
                                 ("W1 fully observed","eng_first_seen")],parameterized=True)
    eng_trend = book.sheet("Weighted activity trajectory","cohort",eng_rate,dimension="age",mark="Line",
                           parameterized=True,details=("eng_active","eng_seen"))
    heat = book.sheet("Cohort activity · light to dark = lower to higher","cohort",eng_rate,dimension="age",
                      row_dimension="entry_period",mark="Square",parameterized=True,details=("eng_active","eng_seen"))
    channel = age_rate(cohort,5,"active_members","mature_members","channel_rate","Window 6 activity",f" AND {select}")
    eng_channels = book.sheet("Sixth-window activity by channel","cohort",channel,dimension="channel",
                              color=PURPLE,parameterized=True,label=True)
    book.page("Member engagement","Member engagement & cohort intelligence",
              "Synthetic operations · day 360 · cohort index counts 30-day entry blocks from day 0",
              eng_cards,[(heat,2,50,55,35),(eng_trend,58,50,40,19),(eng_channels,58,69,40,16)],
              "Compare cohorts at the same follow-up age. Blank cells indicate incomplete follow-up or an excluded segment. Activity is evaluated separately in each window.",
              params=("Engagement program","Enrollment channel","Entry cohort"),parameterized=True)

    select_coverage = '([Parameters].[Coverage program]="All" OR [program]=[Parameters].[Coverage program])'
    metric(eligibility,"filtered_enroll","Total enrollments",f"SUM(IF {select_coverage} THEN [enrollments] END)")
    for key, title, value in (("filtered_covered","Covered","covered"),("missing_record","Missing record","no record"),
                              ("outside_interval","Outside interval","outside interval")):
        metric(eligibility,key,title,f'SUM(IF {select_coverage} AND [coverage]="{value}" THEN [enrollments] ELSE 0 END)')
    metric(eligibility,"filtered_share","Coverage at entry","[filtered_covered]/[filtered_enroll]",pct)
    metric(eligibility,"exception_rate","Discrepancy rate","([missing_record]+[outside_interval])/[filtered_enroll]",pct)
    enrollment_cards = cards("eligibility",[("Enrollments","filtered_enroll"),("Covered","filtered_covered"),
                                    ("Coverage","filtered_share"),("No record","missing_record"),
                                    ("Date issues","outside_interval"),("Exceptions %","exception_rate")],parameterized=True)
    coverage_mix = book.sheet("Coverage status counts","eligibility","filtered_enroll",dimension="coverage",
                              label=True,parameterized=True)
    metric(eligibility,"exception_count","Enrollments needing review",
           f'SUM(IF {select_coverage} AND [coverage]<>"covered" THEN [enrollments] ELSE 0 END)')
    queue = book.sheet("Coverage exceptions to investigate","eligibility","exception_count",dimension="coverage",
                       color=AMBER,label=True,parameterized=True)
    book.page("Enrollment and eligibility","Enrollment & eligibility reconciliation",
              "Synthetic operations · one enrollment per member · coverage determined on the entry date",
              enrollment_cards,[(coverage_mix,2,50,47,34),(queue,51,50,47,34)],
              "Exception queue  |  Missing record → check the eligibility feed.  Outside interval → verify effective dates.",
              params=("Coverage program",),parameterized=True)

    clinical_cards = cards("clinical_ascertainment",[("Follow-up yield",yield_rate),("Synthea patients",patient_total),
                                                      ("Adult baselines",adult),("Paired weights",pair)])
    book.sources["clinical_change"].find("column[@name='[direction]']").set("caption","Weight change category")
    direction = book.sheet("Paired weight change","clinical_change","patients",dimension="direction",
                           color=PURPLE,aggregate=False,label=True)
    for label,key in (("All patients",patient_total),("Adult baseline",adult),("Paired",pair)):
        clinical_cards.append(cards("clinical_ascertainment",[(label,key)])[0])
    book.page("Clinical availability","Clinical data availability & outcomes",
              "Separate Synthea population · paired weights measured 90–180 days after adult baseline",
              clinical_cards[:4],
              [(clinical_cards[4],2,43,16,12),(clinical_cards[5],2,56,16,12),(clinical_cards[6],2,69,16,12),
               (direction,20,43,78,41)],
              "Only 40 of 925 adult baselines contributed a pair. Median paired change was 0.0 kg. The clinical sample has its own population and follow-up process.")

    selected_first = age_rate(scenario,0,"selected_active","selected_members","scenario_first","Selected W1 activity")
    selected_sixth = age_rate(scenario,5,"selected_active","selected_members","scenario_sixth","Selected W6 activity")
    metric(scenario,"point_change","Change in percentage points","100 * ([scenario_sixth]-[scenario_first])","n0.00")
    metric(scenario,"scenario_size","Fully observed in W6","SUM(IF [age]=5 THEN [selected_members] END)")
    sensitivity_cards = cards("sensitivity",[("W1 activity rate",selected_first),("W6 activity rate",selected_sixth),
                          ("Change (pp)","point_change"),("Fully observed · W6","scenario_size")],parameterized=True)
    metric(scenario,"scenario_active","Active members","SUM([selected_active])")
    metric(scenario,"scenario_seen","Fully observed","SUM([selected_members])")
    condition='[cutoff]=[Parameters].[Reporting day] AND [cohort]="All mature"'
    metric(scenario,"reference_rate","All mature reference",
           f"SUM(IF {condition} THEN [numerator] END)/SUM(IF {condition} THEN [denominator] END)",pct)
    selected = book.sheet("Selected population activity","sensitivity","selected_rate",dimension="age",mark="Line",
                          details=("scenario_active","scenario_seen"),parameterized=True)
    reference = book.sheet("All mature reference activity","sensitivity","reference_rate",dimension="age",mark="Line",
                           color=PURPLE,parameterized=True)
    detail = [book.sheet(title,"sensitivity",key,row_dimension="age",mark="Text",parameterized=True)
              for title,key in (("Active","scenario_active"),("Observed","scenario_seen"),("Rate","selected_rate"))]
    book.page("Cohort sensitivity","Cohort sensitivity & methodology lab",
              "Synthetic operations · All mature changes by window · Six full windows holds membership fixed",
              sensitivity_cards,[(selected,2,50,49,18),(reference,2,68,49,18),(detail[0],52,50,15,36),(detail[1],68,50,15,36),(detail[2],84,50,14,36)],
              "Compare like windows at the same reporting cutoff. The fixed cohort tests how changing follow-up eligibility affects the simulated activity decline.",
              params=("Cohort rule","Reporting day"),parameterized=True)


def main():
    temp = OUTPUT.with_suffix(".tmp")
    with ZipFile(BASELINE) as source:
        model = ET.fromstring(source.read(XML))
        book = Workbook(model)
        build_pages(book,source)
        book.finish()
        with ZipFile(temp,"w",ZIP_DEFLATED) as out:
            for name in source.namelist():
                data = ET.tostring(model,encoding="utf-8",xml_declaration=True) if name == XML else source.read(name)
                out.writestr(name,data)
        with ZipFile(temp) as out:
            if out.testzip() or len(model.findall("./dashboards/dashboard")) != 5:
                raise ValueError("Invalid five-dashboard workbook")
            for name in source.namelist():
                if name != XML and source.read(name) != out.read(name):
                    raise ValueError(f"Packaged data changed: {name}")
    temp.replace(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    main()



