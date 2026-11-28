"""Draw report from the saved SQL sensitivity output using ReportLab charts."""
import csv
from pathlib import Path
from reportlab.graphics import renderSVG
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib.colors import HexColor

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":
    build = ROOT / "build"
    with (build / "sensitivity.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["cutoff"] == "360" and r["cohort"] == "All mature"]
    drawing = Drawing(920, 370)
    ink = HexColor("#153d43")
    drawing.add(String(35, 325, "Engagement across six follow-up windows", fontName="Helvetica-Bold", fontSize=25, fillColor=ink))
    drawing.add(String(35, 296, "500,000 synthetic enrollments   /   Report through day 360", fontSize=13, fillColor=ink))
    for x, key, title, limit, step, scale, color in (
            (55,"active_pct","Members with activity (%)",100,20,1,"#007b73"),
            (510,"denominator","Members with a complete window (thousands)",500,100,1000,"#48728a")):
        chart = VerticalBarChart()
        chart.x, chart.y, chart.width, chart.height = x, 85, 340, 155
        chart.data = [[float(r[key])/scale for r in rows]]
        chart.categoryAxis.categoryNames = [str(int(r["age"])+1) for r in rows]
        chart.valueAxis.valueMin, chart.valueAxis.valueMax, chart.valueAxis.valueStep = 0, limit, step
        chart.valueAxis.visibleGrid = True
        chart.valueAxis.gridStrokeColor = HexColor("#dbe6e6")
        chart.bars[0].fillColor = HexColor(color)
        chart.bars[0].strokeColor = None
        drawing.add(String(x, 258, title, fontName="Helvetica-Bold", fontSize=13, fillColor=ink))
        drawing.add(chart)
        drawing.add(String(x+75, 48, "30-day window since enrollment", fontSize=11, fillColor=ink))
    drawing.add(String(35, 14, "Members enter each denominator after the full window elapses. Activity requires at least one engagement event.", fontSize=11, fillColor=ink))
    renderSVG.drawToFile(drawing, str(build / "engagement_evidence.svg"))
