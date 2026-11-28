"""Package local CSV aggregates into a native Tableau workbook without a server."""
import copy
import hashlib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
E=ET.SubElement


def datasource(parent,name,fields):
    ds=E(parent,"datasource",{"inline":"true","name":name,"version":"18.1"})
    con=E(ds,"connection",{"class":"textscan","directory":"Data","filename":name+".csv","separator":",","header":"yes","charset":"UTF-8"})
    E(con,"relation",{"name":name,"table":"["+name+".csv]","type":"table"})
    for field,(caption,dtype,role) in fields.items():
        col=E(ds,"column",{"name":"["+field+"]","caption":caption,"datatype":dtype,"role":role,
                           "type":"quantitative" if role=="measure" else "nominal"})
        if field=="activity_rate":
            col.set("default-format","p0%")
            E(col,"calculation",{"class":"tableau","formula":"SUM([active_members])/SUM([mature_members])"})
    snapshot = ROOT / "extracts"
    csv_bytes = (ROOT / "build" / (name + ".csv")).read_bytes()
    if hashlib.sha256(csv_bytes.replace(b"\r\n", b"\n")).hexdigest() != (snapshot / (name + ".sha256")).read_text().strip():
        raise ValueError(f"Refresh the {name} Tableau extract for the changed CSV before packaging")
    ds.append(ET.parse(snapshot / (name + ".xml")).getroot())
    return ds


def parameter_source(parent):
    source=E(parent,"datasource",{"name":"Parameters","version":"18.1","inline":"true","hasconnection":"false"})
    for name,values in [("Cohort rule",('"All mature"','"Six full windows"','"Covered at entry"')),("Reporting day",("360","270"))]:
        datatype="string" if name=="Cohort rule" else "integer"
        col=E(source,"column",{"caption":name,"name":f"[{name}]","datatype":datatype,"role":"measure","type":"nominal" if datatype=="string" else "quantitative","param-domain-type":"list","value":values[0]})
        E(col,"calculation",{"class":"tableau","formula":values[0]})
        members=E(col,"members")
        for value in values:
            E(members,"member",value=value)
    return source


def add_parameters(container, references, parameters):
    E(references,"datasource",name="Parameters")
    deps=E(container,"datasource-dependencies",datasource="Parameters")
    for col in parameters.findall("column"):
        deps.append(copy.deepcopy(col))


def sheet(parent,title,ds,dimension,measure,parameters=None):
    ws=E(parent,"worksheet",name=title)
    table=E(ws,"table")
    view=E(table,"view")
    name=ds.get("name")
    E(E(view,"datasources"),"datasource",name=name)
    if parameters is not None:
        add_parameters(view,view.find("datasources"),parameters)
    deps=E(view,"datasource-dependencies",datasource=name)
    for col in ds.findall("column"):
        deps.append(copy.deepcopy(col))
    def instance(field,agg,kind,derivation,dtype):
        token=f"[{agg}:{field}:{kind}]"
        E(deps,"column-instance",{"column":f"[{field}]","derivation":derivation,"name":token,"pivot":"key","type":dtype})
        return f"[{name}].{token}"
    horizontal=instance(dimension,"none","nk","None","nominal")
    aggregate=measure in ("activity_rate","selected_rate")
    vertical=instance(measure,"usr" if aggregate else "sum","qk","User" if aggregate else "Sum","quantitative")
    E(view,"aggregation",value="true")
    E(table,"style")
    pane=E(E(table,"panes"),"pane",{"id":"1","selection-relaxation-option":"selection-relaxation-allow"})
    E(E(pane,"view"),"breakdown",value="auto")
    E(pane,"mark",{"class":"Bar"})
    style=E(E(pane,"style"),"style-rule",element="mark")
    E(style,"format",attr="color",value="#15766e")
    if parameters is not None:
        E(style,"format",attr="mark-labels-show",value="true")
    E(table,"rows").text=vertical
    E(table,"cols").text=horizontal


def main():
    build=ROOT/"build"
    root=ET.Element("workbook",{"version":"18.1","source-build":"2026.3.0 (20263.26.1120.1648)","source-platform":"win","original-version":"18.1"})
    sources=E(root,"datasources")
    dimensions={"program":"Program","channel":"Enrollment channel","age":"30-day window (0 = first)",
                "coverage":"Eligibility at enrollment","entry_period":"Entry period"}
    fields={k:(v,"integer" if k in ("age","entry_period") else "string","dimension") for k,v in dimensions.items()}
    for k,caption in [("mature_members","Fully observed members"),("active_members","Active members"),("events","Engagement events")]:
        fields[k]=(caption,"integer","measure")
    fields["activity_rate"]=("Active share","real","measure")
    cohorts=datasource(sources,"cohort",fields)
    coverage=datasource(sources,"eligibility",{k:fields[k] for k in ("program","coverage")} | {"enrollments":("Enrollments","integer","measure")})
    sheets=E(root,"worksheets")
    specs=[("Activity by follow-up window",cohorts,"age","activity_rate"),
           ("Fully observed population",cohorts,"age","mature_members"),
           ("Enrollments by program",coverage,"program","enrollments"),
           ("Eligibility at entry",coverage,"coverage","enrollments")]
    pages=[
        ("Engagement and follow-up","Synthetic members  |  Rates include all enrollment coverage statuses. Each window has its own denominator.",specs[:2]),
        ("Enrollment reconciliation","Synthetic enrollments  |  One enrollment per member. Coverage is evaluated on the entry date.",specs[2:4])]
    inputs = [cohorts,coverage]
    clinical_files = [build/(name+".csv") for name in ("clinical_ascertainment","clinical_change")]
    if any(path.exists() for path in clinical_files):
        clinical_views=[]
        for name,axis,title in [
            ("clinical_ascertainment","status","Availability of paired adult weights"),
            ("clinical_change","direction","Weight change among paired adults")]:
            ds=datasource(sources,name,{axis:("Observation group","string","dimension"),
                                        "patients":("Synthetic patients","integer","measure")})
            inputs.append(ds)
            clinical_views.append((title,ds,axis,"patients"))
        specs.extend(clinical_views)
        pages.append(("Clinical outcomes","Synthea sample  |  Weight change uses adults with a follow-up at 90-180 days after baseline.",clinical_views))
    parameters=parameter_source(sources)
    scenario=datasource(sources,"sensitivity",{
        "age":fields["age"], "cohort":("Population rule","string","dimension"),
        "cutoff":("Observation cutoff","integer","dimension"),
        "numerator":("Active members","integer","measure"),
        "denominator":("Observed members","integer","measure")})
    condition="[cohort] = [Parameters].[Cohort rule] AND [cutoff] = [Parameters].[Reporting day]"
    for name,caption,formula in [
            ("selected_members","Members in selected population",f"IF {condition} THEN [denominator] END"),
            ("selected_active","Active in selected population",f"IF {condition} THEN [numerator] END"),
            ("selected_rate","Active share of selected population","SUM([selected_active])/SUM([selected_members])")]:
        col=ET.Element("column",{"name":f"[{name}]","caption":caption,"role":"measure","datatype":"real" if name=="selected_rate" else "integer","type":"quantitative"})
        if name=="selected_rate":
            col.set("default-format","p0.00%")
        E(col,"calculation",{"class":"tableau","formula":formula})
        scenario.insert(list(scenario).index(scenario.find("extract")),col)
    comparison=[("Activity under the selected rule",scenario,"age","selected_rate"),
                ("Members behind each rate",scenario,"age","selected_members")]
    inputs.append(scenario)
    specs.extend(comparison)
    pages.append(("Cohort comparison","Choose a reporting day and population. Six full windows follows the same members for all 180 days.",comparison))
    for title,ds,x,y in specs:
        sheet(sheets,title,ds,x,y,parameters if ds is scenario else None)
    dashboards=E(root,"dashboards")
    windows=E(root,"windows",{"source-height":"760"})
    for headline,subtitle,views in pages:
        dashboard=E(dashboards,"dashboard",name=headline)
        E(dashboard,"style")
        E(dashboard,"size",{"sizing-mode":"automatic"})
        dashboard_sources=E(dashboard,"datasources")
        for source in dict.fromkeys(ds.get("name") for _,ds,_,_ in views):
            E(dashboard_sources,"datasource",name=source)
        is_comparison=headline=="Cohort comparison"
        if is_comparison:
            add_parameters(dashboard,dashboard_sources,parameters)
        window=E(windows,"window",{"class":"dashboard","name":headline,"maximized":"true" if headline == pages[0][0] else "false"})
        viewpoints=E(window,"viewpoints")
        for title,*_ in views:
            E(E(viewpoints,"viewpoint",name=title),"zoom",type="entire-view")
        E(window,"active",id="-1")
        E(window,"device-preview")
        zones=E(dashboard,"zones")
        E(zones,"zone",{"id":"1","type-v2":"layout-basic","x":"0","y":"0","w":"100000","h":"100000"})
        for j,(msg,size) in enumerate([(headline,"22"),(subtitle,"11")]):
            z=E(zones,"zone",{"is-floating":"true","id":str(j+2),"type-v2":"text","x":"2000","y":str(2000+j*6000),"w":"96000","h":"6000"})
            E(E(z,"formatted-text"),"run",fontsize=size,fontcolor="#123332").text=msg
        if is_comparison:
            for index,name in enumerate(("Cohort rule","Reporting day")):
                E(zones,"zone",{"is-floating":"true","id":str(20+index),"type-v2":"paramctrl","mode":"compact","param":f"[Parameters].[{name}]","x":str(2000+index*45500),"y":"13700","w":"42000","h":"10000"})
        for j,(title,*_) in enumerate(views):
            E(zones,"zone",{"is-floating":"true","id":str(j+4),"name":title,"x":"2000","y":str(25500+j*36500 if is_comparison else 15500+j*41500),"w":"96000","h":"35500" if is_comparison else "40500"})
    for title,*_ in specs:
        cards=E(E(windows,"window",{"class":"worksheet","name":title}),"cards")
        left=E(E(cards,"edge",name="left"),"strip",size="160")
        for card in ("pages","filters","marks"):
            E(left,"card",type=card)
        top=E(cards,"edge",name="top")
        for card in ("columns","rows","title"):
            E(E(top,"strip",size="2147483647"),"card",type=card)
    package=build/"Population_Intelligence.twbx"
    with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("Population Intelligence.twb",ET.tostring(root,encoding="utf-8",xml_declaration=True))
        for ds in inputs:
            name=ds.get("name")
            z.write(ROOT/"extracts"/(name+".hyper"),"Data/Extracts/"+name+".hyper")
            z.write(build/(name+".csv"),"Data/"+name+".csv")
    with zipfile.ZipFile(package) as z:
        if z.testzip():
            raise ValueError("Workbook package is corrupt")
        model=ET.fromstring(z.read("Population Intelligence.twb"))
        if not model.get("source-build"):
            raise ValueError("Tableau requires workbook source-build metadata")
        for ws in model.findall("./worksheets/worksheet"):
            if [child.tag for child in ws.find("table")] != ["view","style","panes","rows","cols"]:
                raise ValueError(f"Invalid Tableau worksheet element order in {ws.get('name')}")
        for conn in model.findall(".//connection"):
            z.getinfo(conn.get("dbname") if conn.get("class") == "hyper" else conn.get("directory")+"/"+conn.get("filename"))
        names={ws.get("name") for ws in model.findall("./worksheets/worksheet")}
        for zone in model.findall(".//zone[@name]"):
            if zone.get("name") not in names:
                raise ValueError("Unresolved worksheet")
    print(package)


if __name__=="__main__":
    main()



