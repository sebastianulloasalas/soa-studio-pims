"""Exportación del SoA y del informe de brechas a XLSX y PDF."""
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .. import project
from . import soa

HEAT = ["F87171", "FB923C", "FBBF24", "A3E635", "4ADE80", "2DD4BF"]
PRIO = {"critica": "Crítica", "alta": "Alta", "media": "Media", "baja": "Baja", "ok": "Cumple"}


def _safe(v):
    """Evita inyección de fórmulas en Excel."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def _head(ws, headers):
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="4C3FD1")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"


def _fit(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def soa_xlsx() -> bytes:
    rs, dash = soa.rows(), soa.dashboard()
    wb = Workbook()
    ws = wb.active
    ws.title = "SoA"
    _head(ws, ["Control", "Nombre", "Tema", "Ref. 2013", "Aplicable", "Justificación", "Responsable", "Madurez", "Objetivo", "Evidencias"])
    for r in rs:
        ws.append([r["id"], _safe(r["name"]), r["domain_label"], ", ".join(r["refs2013"]) or ("Nuevo" if r["is_new"] else "—"), "Sí" if r["applicable"] else "No",
                   _safe(r["justification"]), _safe(r["responsible"]), r["maturity"], r["target"], r["evidence_count"]])
        ws.cell(ws.max_row, 8).fill = PatternFill("solid", fgColor=HEAT[r["maturity"]])
    ws.auto_filter.ref = ws.dimensions
    _fit(ws, [9, 48, 15, 22, 11, 44, 20, 10, 10, 11])
    s = wb.create_sheet("Resumen")
    _head(s, ["Tema", "Controles", "Aplicables", "Madurez media", "Cumplimiento %"])
    for d in dash["domains"]:
        s.append([d["label"], d["total"], d["applicable"], d["avg_maturity"], d["compliance"]])
    s.append(["Global", dash["total"], dash["applicable"], "", dash["compliance"]])
    _fit(s, [18, 12, 12, 15, 16])
    g = wb.create_sheet("Brechas")
    _head(g, ["Control", "Nombre", "Madurez", "Objetivo", "Brecha", "Prioridad", "Acción sugerida"])
    for x in soa.gap_analysis():
        g.append([x["id"], _safe(x["name"]), x["maturity"], x["target"], x["gap"], PRIO[x["priority"]], x["action"]])
    _fit(g, [9, 48, 10, 10, 9, 11, 80])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _table(data, widths, header_color="#4C3FD1"):
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9CCE0")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F5FC")])]))
    return t


def _p(text, style):
    return Paragraph(escape(str(text or "")), style)


def _doc(title, subtitle, story_fn) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.4 * cm, rightMargin=1.4 * cm, topMargin=1.4 * cm, bottomMargin=1.4 * cm, title=title)
    st = getSampleStyleSheet()
    cell = ParagraphStyle("cell", parent=st["BodyText"], fontSize=7.5, leading=9)
    story = [Paragraph(escape(title), st["Title"]), Paragraph(escape(subtitle), st["Normal"]), Spacer(1, 10)]
    story += story_fn(st, cell)
    doc.build(story)
    return buf.getvalue()


def soa_pdf() -> bytes:
    rs, dash = soa.rows(), soa.dashboard()

    def build(st, cell):
        summ = [["Tema", "Controles", "Aplicables", "Madurez media", "Cumplimiento"]] + [
            [d["label"], d["total"], d["applicable"], d["avg_maturity"], f"{d['compliance']}%"] for d in dash["domains"]]
        summ.append(["Global", dash["total"], dash["applicable"], "", f"{dash['compliance']}%"])
        data = [["Control", "Nombre", "Aplicable", "Justificación", "Responsable", "Mad.", "Obj."]]
        for r in rs:
            data.append([r["id"], _p(r["name"], cell), "Sí" if r["applicable"] else "No", _p(r["justification"], cell), _p(r["responsible"], cell), r["maturity"], r["target"]])
        return [_table(summ, [5 * cm, 3 * cm, 3 * cm, 3.5 * cm, 3.5 * cm]), Spacer(1, 12),
                _table(data, [1.5 * cm, 7 * cm, 1.8 * cm, 8.5 * cm, 4 * cm, 1.2 * cm, 1.2 * cm])]

    return _doc("Declaración de Aplicabilidad (SoA)", f"{project.get()['name']} · {project.get()['framework']} · generado el {date.today().isoformat()}", build)


def gaps_pdf() -> bytes:
    gaps = [g for g in soa.gap_analysis() if g["gap"] > 0]

    def build(st, cell):
        if not gaps:
            return [Paragraph("No hay brechas abiertas frente al objetivo.", st["Normal"])]
        data = [["Prioridad", "Control", "Mad.", "Obj.", "Brecha", "Impacto", "Acción sugerida"]]
        for g in gaps:
            data.append([PRIO[g["priority"]], _p(f"{g['id']} {g['name']}", cell), g["maturity"], g["target"], g["gap"], g["impact"], _p(g["action"], cell)])
        return [_table(data, [2 * cm, 7.5 * cm, 1.2 * cm, 1.2 * cm, 1.5 * cm, 1.6 * cm, 10.5 * cm], "#B4326E")]

    return _doc("Informe de brechas y hallazgos", f"{project.get()['name']} · {len(gaps)} controles por debajo del objetivo · {date.today().isoformat()}", build)
