"""Native dashboard presentation built from the checked operational and clinical data."""

import csv
import json
from uuid import NAMESPACE_URL, uuid5

from build_executive_pilot import add_zone, text_panel
from redesign_workbook import AMBER, BLUE, CANVAS, E, NAVY, PURPLE, TEAL, ET, calculated

SLATE = "#475569"
RED = "#CE6655"
WHITE = "#FFFFFF"
TABLEAU_BLUE = "#4E79A7"
TABLEAU_ORANGE = "#F28E2B"
TABLEAU_RED = "#E15759"
TABS = {
    "Start Here": "Start Here",
    "Overview": "Executive Overview",
    "Enrollment": "Enrollment & Eligibility",
    "Engagement": "Member Engagement",
    "Clinical": "Clinical Outcomes",
    "Explore": "Explore the Data",
}
DIRECTORY = [
    ("Overview", "Review performance and choose what to investigate first."),
    ("Enrollment", "Find missing eligibility records and coverage-date mismatches."),
    ("Engagement", "Compare activity across entry cohorts, programs and channels."),
    ("Clinical", "See whether follow-up measures are sufficient to evaluate outcomes."),
    ("Explore", "Test what changes when you choose a different population or cutoff."),
]


def ident(label):
    return "{" + str(uuid5(NAMESPACE_URL, f"healthcare-portfolio/{label}")).upper() + "}"


def button(zones, bounds, label, target, color, size=10):
    zone = add_zone(zones, bounds, **{"type-v2": "dashboard-object"})
    item = E(zone, "button", {"action": f'tabdoc:goto-sheet window-id="{ident(target)}"', "button-type": "text"})
    visual = E(item, "button-visual-state")
    E(visual, "caption").text = label
    E(visual, "button-caption-font-style", fontcolor=WHITE, fontname="Tableau Bold", fontsize=str(size))
    E(visual, "format", attr="background-color", value=color)


def panel(zones, bounds, headline, detail, background=WHITE, accent=NAVY, size=14):
    text_panel(zones, bounds, [(headline + "\n", size, accent, True), (detail, 11, SLATE, False)], background)


def landing(book, report):
    book.page("Start Here", "", "", ["Enrolled"], [], "")
    page = book.dashboards[-1]
    window = book.windows[-1]
    zones = page.find("zones")
    zones[:] = list(zones)[:1]
    window.find("viewpoints").clear()
    text_panel(zones, (0, 0, 100, 100), [(" ", 8, NAVY, False)], CANVAS)
    text_panel(zones, (0, 10, 100, 25), [(" ", 8, WHITE, False)], NAVY)
    text_panel(zones, (3, 12, 65, 19), [
        ("INDEPENDENT ANALYTICS PORTFOLIO   /   ANKITH JALAGAM\n", 11, "#B5E9E4", True),
        ("Healthcare Population Intelligence\n", 29, WHITE, True),
        ("Enrollment, Engagement, Clinical Data Availability & Operational Decision Support", 12, "#D9E7F3", False),
    ], NAVY)
    button(zones, (75, 18, 21, 8), "View Executive Overview", "Overview", "#126964", 12)
    counts = [
        (f"{report['members']:,}", "Synthetic enrollments", BLUE),
        (f"{report['events']/1_000_000:.2f}M", "Generated engagement events", TEAL),
        (f"{sum(row[0] for row in report['by_age'])/1_000_000:.2f}M", "Observed member-windows", PURPLE),
        (f"{len(book.params.find('./column[@name="[Coverage program]"]/members'))-1}", "Simulated programs", AMBER),
    ]
    for i, (value, caption, color) in enumerate(counts):
        x = 3 + i * 23.6
        text_panel(zones, (x, 37, 22.2, 1), [(" ", 6, color, False)], color)
        panel(zones, (x, 38, 22.2, 12), value, caption, size=24)
    panel(zones, (3, 52, 93, 8), "What would you investigate first?",
          "A hypothetical healthcare organization needs to understand declining activity, resolve coverage issues and decide whether enough follow-up measurements exist to evaluate outcomes.", CANVAS)
    for i, (key, description) in enumerate(DIRECTORY):
        x = 3 + 18.8 * i
        button(zones, (x, 63, 17.7, 5.6), TABS[key], key, "#284465", 10)
        text_panel(zones, (x, 68.6, 17.7, 9.2), [(description, 10, SLATE, False)], WHITE)
    panel(zones, (3, 80, 45.5, 16), "How to use the dashboards",
          "Use the header to switch pages. Choose a filter or scenario and hover over chart marks for details. On Engagement, select a program bar and choose All in the menu to reset.", WHITE)
    panel(zones, (50, 80, 46, 16), "Data and interpretation",
          "Operational records are simulated. The separate Synthea sample contains synthetic clinical records. Activity uses complete 30-day windows. SQL, Python, DuckDB, dbt, SQLite and Parquet support independent reconciliation.", WHITE)
    return page, window


def sheet_table(book, name):
    return book.sheets.find(f"./worksheet[@name='{name}']/table")


def replace_view(page, window, old, new):
    page.find(f"./zones/zone[@name='{old}']").set("name", new)
    window.find(f"./viewpoints/viewpoint[@name='{old}']").set("name", new)


def chart_zone(page, name):
    return page.find(f"./zones/zone[@name='{name}']")


def field_caption(book, source, field, caption):
    book.sources[source].find(f"./column[@name='[{field}]']").set("caption", caption)
    for item in book.sheets.findall(f".//datasource-dependencies[@datasource='{source}']/column[@name='[{field}]']"):
        item.set("caption", caption)


def dimension(source, name, caption, formula):
    col = ET.Element("column",name=f"[{name}]",caption=caption,datatype="string",role="dimension",type="nominal")
    E(col,"calculation",{"class":"tableau","formula":formula})
    source.insert(list(source).index(source.find("extract")),col)
    return name


def aliases(book, source, field, labels, force_type=None):
    columns = [book.sources[source].find(f"./column[@name='[{field}]']"),
               *book.sheets.findall(f".//datasource-dependencies[@datasource='{source}']/column[@name='[{field}]']")]
    for column in columns:
        if force_type:
            column.set("type", force_type)
        group = E(column, "aliases")
        for key, label in labels:
            E(group, "alias", key=key, value=label)


def apply_palette(table, field, colors):
    pane = table.find("./panes/pane")
    encodings = pane.find("encodings")
    if encodings.find("color") is None:
        E(encodings, "color", column=field)
    pane_rule = pane.find("./style/style-rule")
    fixed = pane_rule.find("./format[@attr='color']")
    if fixed is not None:
        pane_rule.remove(fixed)
    rule = ET.Element("style-rule", element="mark")
    table.find("style").insert(0, rule)
    palette = E(rule, "encoding", attr="color", field=field, type="palette")
    for category, color in colors:
        E(E(palette, "map", to=color.lower()), "bucket").text = f'"{category}"'


def coverage_colors(table):
    apply_palette(table, "[eligibility].[none:coverage:nk]",
                  (("covered", TABLEAU_BLUE), ("no record", TABLEAU_ORANGE), ("outside interval", TABLEAU_RED)))


def executive(book, pair, move, title):
    page, window = pair
    zones = page.find("zones")
    question, scope = zones[3].findall("./formatted-text/run")
    question.text = "Where should leadership investigate first?\n"
    scope.text = "Day 360 · 500,000 synthetic enrollments · Engagement follows the same 250,819 members across six windows"
    conditions = '[cutoff]=360 AND [cohort]="Six full windows"'
    for age, target, caption in ((0,"W1 activity","First-window activity"),(5,"W6 activity","Sixth-window activity")):
        condition = f"{conditions} AND [age]={age}"
        measure = calculated(book.sources["sensitivity"], f"executive_w{age+1}", caption,
                             f"SUM(IF {condition} THEN [numerator] END)/SUM(IF {condition} THEN [denominator] END)",
                             number_format="p0.00%")
        item = book.sheet(f"Executive {caption}", "sensitivity", measure, mark="Text")
        title(book.sheets.find(f"./worksheet[@name='{item}']"), caption)
        replace_view(page, window, target, item)
    fixed = calculated(book.sources["sensitivity"], "executive_fixed", "Share active",
                       f"SUM(IF {conditions} THEN [numerator] END)/SUM(IF {conditions} THEN [denominator] END)",
                       number_format="p0%")
    fixed_chart = book.sheet("Fixed cohort engagement", "sensitivity", fixed, dimension="age", mark="Line", label=True, color=TEAL)
    E(sheet_table(book,fixed_chart).find("./panes/pane/style/style-rule"),"format",attr="mark-markers-mode",value="all")
    title(book.sheets.find(f"./worksheet[@name='{fixed_chart}']"), "Activity after enrollment · same members throughout")
    replace_view(page, window, "Activity by follow-up window", fixed_chart)
    share = calculated(book.sources["eligibility"], "overall_mix", "Share of all enrollments",
                       "SUM([enrollments])/MIN({ FIXED : SUM([enrollments]) })", number_format="p0%")
    # Build after the new measure exists so the worksheet has the full dependency definition.
    mix = book.sheet("Executive coverage composition", "eligibility", share, dimension="coverage")
    table = sheet_table(book, mix)
    table.find("cols").text, table.find("rows").text = table.find("rows").text, None
    coverage_colors(table)
    title(book.sheets.find(f"./worksheet[@name='{mix}']"), "Coverage at enrollment")
    replace_view(page, window, "Eligibility at enrollment", mix)
    move(chart_zone(page, mix),61,40,36,22)
    text_panel(zones,(61,62,36,12), [
        ("■ ",11,TABLEAU_BLUE,True), ("Covered 94.99%   ",11,NAVY,False),
        ("■ ",11,TABLEAU_ORANGE,True), ("Missing record 1.80%\n",11,NAVY,False),
        ("■ ",11,TABLEAU_RED,True), ("Outside coverage dates 3.21% · 5.01% total exceptions",11,NAVY,False),
    ], WHITE)


def enrollment_details(book, pair, move, append_chart, title):
    page, window = pair
    zones = page.find("zones")
    coverage = book.sources["eligibility"]
    rate = calculated(coverage,"overall_program_exception_rate","Share needing review",
                      'SUM(IF [coverage]<>"covered" THEN [enrollments] END)/SUM([enrollments])',
                      number_format="p0.00%")
    program_chart = book.sheet("Exception rates by program","eligibility",rate,dimension="program",label=True)
    title(book.sheets.find(f"./worksheet[@name='{program_chart}']"),"Overall exception rates · nearly equal at 5.01% and 5.00%")
    move(chart_zone(page,"Coverage mix by selected program"),2,49,43,16)
    move(chart_zone(page,"Coverage exceptions to investigate"),46,49,52,27)
    text_panel(zones,(2,65,43,5),[
        ("■ ",11,TABLEAU_BLUE,True),("Covered     ",10,SLATE,False),
        ("■ ",11,TABLEAU_ORANGE,True),("Missing record     ",10,SLATE,False),
        ("■ ",11,TABLEAU_RED,True),("Outside coverage dates",10,SLATE,False),
    ], WHITE)
    append_chart(book,page,window,program_chart,(2,71,43,17))
    panel(zones,(46,77,25,11),"Outside coverage dates","Verify start and end dates with the coverage owner.", "#FCEDEA", size=12)
    panel(zones,(72,77,26,11),"Missing eligibility record","Check eligibility feed completeness with the intake owner.", "#FFF4DF", size=12)


def clinical_comparison(pair, build, move):
    page, _ = pair
    zones = page.find("zones")
    with (build / "clinical_windows.csv").open(newline="") as src:
        rows = list(csv.DictReader(src))
    for zone in list(zones):
        if any("Longer follow-up window" in (run.text or "") for run in zone.findall("./formatted-text/run")):
            zones.remove(zone)
    for i, zone in enumerate(zones, 1):
        zone.set("id", str(i))
    move(chart_zone(page, "Paired weight change"),52,43,46,44)
    panel(zones,(2,74,48,4),"Qualifying follow-up by measurement window","",size=12)
    # Each row uses the same 925 adult baselines and a common 0–100% scale.
    for i, (row, color) in enumerate(zip(rows, (PURPLE, TEAL))):
        pairs, baselines = int(row["paired"]), int(row["baselines"])
        y = 78 + i*5
        share = pairs / baselines
        text_panel(zones,(2,y,48,4),[(f"{row['window']}  ·  {pairs:,} of {baselines:,}  ·  {share:.2%}",11,NAVY,False)],WHITE)
        text_panel(zones,(2,y+3.8,48,0.9),[(" ",6,SLATE,False)],"#DEE5EF")
        text_panel(zones,(2,y+3.8,48*share,0.9),[(" ",6,WHITE,False)],color)


def clinical_changes(book, pair, title):
    page, window = pair
    source = book.sources["clinical_change"]
    field = dimension(source,"weight_change_group","Weight change",
                      'CASE [direction] WHEN "Lower weight" THEN "1. Lower" WHEN "Same weight" THEN "2. Unchanged" ELSE "3. Higher" END')
    sheet = book.sheet("Primary-window paired changes","clinical_change","patients",dimension=field,
                       color=PURPLE,label=True,aggregate=False)
    replace_view(page,window,"Paired weight change",sheet)
    title(book.sheets.find(f"./worksheet[@name='{sheet}']"),"Median paired change  0.0 kg  |  40 measured adults")


def engagement_views(book, pair, move, build, title):
    page, window = pair
    source = book.sources["cohort"]
    selection = (
        '([Parameters].[Engagement program]="All" OR [program]=[Parameters].[Engagement program]) AND '
        '([Parameters].[Enrollment channel]="All" OR [channel]=[Parameters].[Enrollment channel]) AND '
        '([Parameters].[Entry cohort]="All" OR STR([entry_period])=[Parameters].[Entry cohort])'
    )
    dimension(source, "engagement_scope", "Engagement scope",
              f'IF {selection} THEN "Include" ELSE "Exclude" END')
    heat = next(zone for zone in page.findall("./zones/zone") if (zone.get("name") or "").startswith("Cohort activity"))
    for name in (heat.get("name"), "Sixth-window activity by channel"):
        view = sheet_table(book, name).find("view")
        deps = view.find("./datasource-dependencies[@datasource='cohort']")
        deps.insert(0, ET.fromstring(ET.tostring(source.find("./column[@name='[engagement_scope]']"))))
        include_category(view, deps, "cohort", "engagement_scope")
    zones = page.find("zones")
    totals = {}
    with (build / "cohort.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            if int(row["age"]) == 5:
                key = (row["program"], row["channel"])
                counts = totals.setdefault(key, [0, 0])
                counts[0] += int(row["active_members"])
                counts[1] += int(row["mature_members"])
    def channel_rate(channel):
        counts = [counts for (_, name), counts in totals.items() if name == channel]
        return sum(active for active, _ in counts) / sum(observed for _, observed in counts)

    channel_gap = 100 * (channel_rate("Assisted") - channel_rate("Self-service"))
    ranked = sorted(totals.items(), key=lambda item: item[1][0] / item[1][1])
    text_panel(zones,(55,65,43,4),[("Investigation priority · lowest sixth-window activity first",12,NAVY,True)],WHITE)
    for i, ((program, channel), (active, observed)) in enumerate(ranked, 1):
        y = 69 + (i-1)*3.35
        color = WHITE if i % 2 == 0 else "#E8F1F3"
        text_panel(zones,(55,y,25,3.35),[(f"{i}.  {program} / {channel}",10,NAVY,i==1)],color)
        text_panel(zones,(80,y,8,3.35),[(f"{active/observed:.2%}",11,TEAL,True)],color)
        text_panel(zones,(88,y,10,3.35),[(f"{observed:,} observed",10,SLATE,False)],color)
    move(heat,2,48,52,25)
    for zone in zones:
        if any("White = unavailable" in (r.text or "") for r in zone.findall("./formatted-text/run")):
            move(zone,33,73,21,5)
            runs = zone.findall("./formatted-text/run")
            runs[0].text = "White = incomplete window"
            for run in runs[1:]:
                run.text = ""
    add_zone(zones,(2,73,30,5),name=heat.get("name"),**{"type-v2":"color","param":"[cohort].[usr:eng_rate:qk]","mode":"compact","show-title":"false"})
    move(chart_zone(page,"Weighted activity trajectory"),2,78,52,11)
    move(chart_zone(page,"Sixth-window activity by channel"),55,48,23,16)
    move(chart_zone(page,"Program comparison at window 6"),79,48,19,16)
    title(book.sheets.find("./worksheet[@name='Program comparison at window 6']"),"Select program")
    for zone in page.findall("./zones/zone"):
        runs = zone.findall("./formatted-text/run")
        if runs and (runs[0].text or "").startswith("Select a program bar"):
            runs[0].text = (f"Assisted exceeds self-service by {channel_gap:.2f} points overall. Investigate this synthetic gap. "
                            "Filters update KPIs, heatmap, trend and channel bars. Program bars and ranking show all segments.")


def percentage_text(field):
    bp = f"INT(ROUND(10000*[{field}], 0))"
    return f'STR(INT({bp}/100))+"."+RIGHT("00"+STR({bp}-100*INT({bp}/100)),2)+"%"'


def count_text(field):
    return (f'IF [{field}]>=1000 THEN STR(INT([{field}]/1000))+","+'
            f'RIGHT("000"+STR(INT([{field}])-1000*INT([{field}]/1000)),3) ELSE STR(INT([{field}])) END')


def include_category(view, dependencies, source, field):
    level = f"[none:{field}:nk]"
    E(dependencies, "column-instance", {
        "column": f"[{field}]", "derivation": "None", "name": level,
        "pivot": "key", "type": "nominal",
    })
    category = ET.Element("filter", {"class": "categorical", "column": f"[{source}].{level}"})
    E(category, "groupfilter", function="member", level=level, member='"Include"')
    view.insert(list(view).index(view.find("aggregation")), category)


def explore_comparison(book, pair, move, title):
    page, window = pair
    scenario = book.sources["sensitivity"]
    relevant = ('[cutoff]=[Parameters].[Reporting day] AND '
                '([cohort]=[Parameters].[Cohort rule] OR [cohort]="All mature")')
    series_rate = calculated(scenario,"comparison_rate","Activity share",
                             f"SUM(IF {relevant} THEN [numerator] END)/SUM(IF {relevant} THEN [denominator] END)",
                             number_format="p0.00%")
    dimension(scenario,"comparison_scope","Comparison scope",f'IF {relevant} THEN "Include" ELSE "Exclude" END')
    compar = book.sheet("Cohort rules on a shared scale","sensitivity",series_rate,dimension="age",
                        row_dimension="cohort",mark="Line",parameterized=True)
    table = sheet_table(book,compar)
    palette = (("All mature", TABLEAU_BLUE), ("Six full windows", TEAL), ("Covered at entry", PURPLE))
    apply_palette(table,"[sensitivity].[none:cohort:nk]",palette)
    E(table.find("./panes/pane/style/style-rule"),"format",attr="mark-markers-mode",value="all")
    view = table.find("view")
    include_category(view, view.find("./datasource-dependencies[@datasource='sensitivity']"),
                     "sensitivity", "comparison_scope")
    title(book.sheets.find(f"./worksheet[@name='{compar}']"),"Activity under the selected rule and All mature")
    replace_view(page,window,"Selected rule vs. all mature",compar)
    move(chart_zone(page,compar),2,50,55,34)
    text_panel(page.find("zones"),(2,84,55,5),[
        ("All three definitions show a similar decline. The table measures the gap against All mature in each window.",
         10,SLATE,False)], WHITE)
    calculated(scenario,"gap_size","Absolute gap","ABS([selected_rate]-[reference_rate])*100",number_format="n0.00")
    detail = calculated(scenario,"window_detail","Active / observed · rate",
                        f'({percentage_text("selected_rate")})+"    /    "+({percentage_text("reference_rate")})+"    /    "+(IF [selected_rate]<[reference_rate] THEN "-" ELSE "+" END)+STR(ROUND([gap_size],2))+" pp"',
                        datatype="string")
    scenario.find("./column[@name='[window_detail]']").set("type","nominal")
    table_name = book.sheet("Selected window detail","sensitivity",detail,row_dimension="age",
                            mark="Text",parameterized=True,details=("scenario_active","scenario_seen","selected_rate"))
    definition = book.sheets.find(f"./worksheet[@name='{table_name}']")
    instance = definition.find(".//column-instance[@column='[window_detail]']")
    instance.set("name","[usr:window_detail:nk]")
    instance.set("type","nominal")
    definition.find(".//encodings/text").set("column","[sensitivity].[usr:window_detail:nk]")
    title(definition,"Window · Selected rate / Reference rate / Gap")
    for name in ("Observed","Rate"):
        page.find("zones").remove(chart_zone(page,name))
        window.find("viewpoints").remove(window.find(f"./viewpoints/viewpoint[@name='{name}']"))
    replace_view(page,window,"Active",table_name)
    move(chart_zone(page,table_name),58,50,40,38)
    for i, node in enumerate(page.find("zones"),1):
        node.set("id",str(i))


def enhance(book, pairs, build, move, append_chart, title):
    pairs["Start Here"] = landing(book, json.loads((build/"run.json").read_text()))
    executive(book,pairs["Overview"],move,title)
    for sheet in ("Coverage mix by selected program","Coverage exceptions to investigate"):
        coverage_colors(sheet_table(book,sheet))
    enrollment_details(book,pairs["Enrollment"],move,append_chart,title)
    clinical_comparison(pairs["Clinical"],build,move)
    clinical_changes(book,pairs["Clinical"],title)
    engagement_views(book,pairs["Engagement"],move,build,title)
    explore_comparison(book,pairs["Explore"],move,title)

    for source, field, caption in (("eligibility","coverage","Status"),("eligibility","overall_program_exception_rate","Rate"),("cohort","channel_rate","Rate"),("cohort","program_w6","Rate"),("cohort","eng_rate","Rate")):
        field_caption(book,source,field,caption)
    for source in ("cohort","sensitivity"):
        field_caption(book,source,"age","Window")
        aliases(book,source,"age",[(str(i),str(i+1)) for i in range(6)])
    aliases(book,"cohort","entry_period",[(str(i), f"Days {i*30+1}–{(i+1)*30}") for i in range(12)])
    for member in book.model.findall(".//column[@name='[Entry cohort]']/members/member"):
        code = member.get("value").strip('"')
        if code.isdigit():
            i = int(code)
            member.set("alias",f"Days {i*30+1}–{(i+1)*30}")
    aliases(book,"eligibility","coverage",[('"covered"',"Covered"),('"no record"',"Missing record"),
                                            ('"outside interval"',"Outside coverage dates")])
    params = book.params.find("./column[@name='[Cohort rule]']")
    params.set("value", '"Six full windows"')
    params.find("calculation").set("formula", '"Six full windows"')
    for copy in book.model.findall(".//datasource-dependencies[@datasource='Parameters']/column[@name='[Cohort rule]']"):
        copy.set("value", '"Six full windows"')
        copy.find("calculation").set("formula", '"Six full windows"')

    for item in book.sheets.findall(".//format[@attr='font-size'][@value='20']"):
        item.set("value","23")
    for key, label in TABS.items():
        page, window = pairs[key]
        for entry in (page,window):
            entry.set("name",label)
        window.set("maximized", "true" if key == "Start Here" else "false")
        E(window,"simple-id",uuid=ident(key))
        E(page,"simple-id",uuid=ident(f"{key}/dashboard"))
        zones = page.find("zones")
        if key != "Start Here":
            header = zones[2]
            E(header.find("zone-style"),"format",attr="padding-left",value="36")
            text = header.find("./formatted-text/run")
            text.text = "Healthcare Population Intelligence\n"
            text.set("fontsize","18")
            subtitle = list(header.find("formatted-text"))[1]
            subtitle.text = label
        else:
            text_panel(zones,(0,0,100,10),[(" ",8,WHITE,False)],NAVY)
            text_panel(zones,(3,2,40,6),[("Ankith Jalagam  /  Analytics Portfolio",14,"#D9E7F3",True)],NAVY)
        for index, tab in enumerate(TABS):
            button(zones,(47 + index*8.5,3.2,8,5),tab,tab,"#126964" if key == tab else "#284465")
        if key == "Overview":
            for index, target in enumerate(("Engagement","Enrollment","Clinical")):
                button(zones,(2+32*index,94,17,4),f"Open {target}",target,"#284465",9)
    book.model.find(".//edit-parameter-action/source").set("dashboard",TABS["Engagement"])
    book.dashboards[:] = [pairs[key][0] for key in TABS]
    book.windows[:] = [pairs[key][1] for key in TABS]
