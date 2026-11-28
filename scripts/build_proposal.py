"""Build the editable HTML and print PDF. Requires reportlab and pypdf (see requirements-artifacts.txt)."""
import hashlib
import html
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Flowable, Paragraph, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "submission"
INK = colors.HexColor("#18333E")
TEAL = colors.HexColor("#007F80")
MUTED = colors.HexColor("#556A74")
PALE = colors.HexColor("#EAF4F3")
WIDTH, HEIGHT = 595.276, 841.89
LEFT, TOP, BOTTOM, CONTENT = 45, 787, 47, 505.276


def setup_fonts():
    base = Path("C:/Windows/Fonts")
    for family, filename in [("Body", "arial.ttf"), ("BodyBold", "arialbd.ttf"), ("BodyItalic", "ariali.ttf")]:
        pdfmetrics.registerFont(TTFont(family, str(base / filename)))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="BodyItalic", boldItalic="BodyBold")


def style(name, size=9, leading=11.7, **kw):
    return ParagraphStyle(name, fontName="Body", fontSize=size, leading=leading,
                          textColor=INK, alignment=TA_LEFT, **kw)


class Diagram(Flowable):
    def __init__(self, kind, number):
        super().__init__()
        self.kind, self.number = kind, number
        self.width, self.height = CONTENT, 108 if kind == "workflow" else 113

    def draw(self):
        c = self.canv
        c.setFillColor(MUTED)
        c.setFont("BodyBold", 8)
        title = "End-to-end workflow" if self.kind == "workflow" else "System architecture"
        c.drawString(0, self.height-11, f"Figure {self.number}. {title}")
        if self.kind == "workflow":
            labels = ["HUMAN<br/>User message", "AI<br/>Extract rule", "CODE<br/>Resolve scope", "HUMAN<br/>Confirm rule",
                      "CODE<br/>Store ledger", "AI<br/>Compact / plan", "CODE<br/>Guard action", "HUMAN / CODE<br/>Approve / execute"]
            for i, label in enumerate(labels):
                row, col = divmod(i, 4)
                x, y, w, h = col*128, 51-row*43, 119, 34
                c.setFillColor(PALE if "AI<" in label else colors.HexColor("#F0F3F5"))
                c.roundRect(x, y, w, h, 4, fill=1, stroke=0)
                p = Paragraph(label, style("node", 8, 10))
                p.wrap(w-12, h)
                p.drawOn(c, x+6, y+6)
                if col < 3:
                    c.setStrokeColor(TEAL)
                    c.line(x+w+1, y+17, x+w+7, y+17)
                    c.line(x+w+5, y+19, x+w+7, y+17)
            c.setStrokeColor(TEAL)
            c.line(499, 51, 499, 46)
            c.line(499, 46, 2, 46)
            c.line(2, 46, 2, 42)
        else:
            entries = [("Presentation", "Streamlit: chat, ledger, approvals, reminders, evidence"),
                       ("Backend", "FastAPI + local keys -> extractor / compactor / typed agent -> Ollama"),
                       ("Deterministic", "Scope resolver | guard | APScheduler | token budgets | metrics"),
                       ("Storage / external", "SQLite + Alembic | ntfy HTTP API (generic consented alerts only)")]
            for i, (label, value) in enumerate(entries):
                y = 70-i*23
                c.setFillColor(PALE if i == 1 else colors.HexColor("#F0F3F5"))
                c.roundRect(0, y, CONTENT, 20, 3, fill=1, stroke=0)
                p = Paragraph(f"<b>{label}</b>  {value}", style("layer", 8, 10))
                p.wrap(CONTENT-16, 20)
                p.drawOn(c, 8, y+5)


def main():
    setup_fonts()
    OUT.mkdir(exist_ok=True)
    spec = importlib.util.spec_from_file_location("proposal_content", ROOT / "proposal/content.py")
    content = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(content)
    costs = json.loads((ROOT / "results/costs.json").read_text())
    refs = json.loads((ROOT / "proposal/references.json").read_text(encoding="utf-8"))
    pages = content.pages(costs, refs)
    pdf = OUT / "Anchor_Proposal.pdf"
    c = canvas.Canvas(str(pdf), pagesize=(WIDTH, HEIGHT))
    c.setTitle("Anchor - AI-4009 Assignment 3 - R&D Product")
    c.setAuthor("Muhammad Zaeem; Muhammad Abdullah Masood; Muhammad Musa Khan (AI assistance declared)")
    table_number = figure_number = 0
    html_pages, layout = [], []
    for page_index, blocks in enumerate(pages, 1):
        flow, hparts = [], []
        for block in blocks:
            kind = block[0]
            if kind == "title":
                flow += [Paragraph(block[1], ParagraphStyle("title", fontName="BodyBold", fontSize=33, leading=37, textColor=TEAL)),
                         Paragraph(block[2], style("subtitle", 13, 17)), Spacer(1, 8)]
                hparts.append(f"<h1>{block[1]}</h1><p class='subtitle'>{block[2]}</p>")
            elif kind == "h":
                flow += [Spacer(1, 7), Paragraph(block[1], ParagraphStyle("heading", fontName="BodyBold", fontSize=12,
                          leading=15, textColor=TEAL, spaceAfter=5))]
                hparts.append(f"<h2>{block[1]}</h2>")
            elif kind == "kicker":
                flow += [Paragraph(block[1], style("kicker", 11, 14)), Spacer(1, 11)]
                hparts.append(f"<h2>{block[1]}</h2>")
            elif kind == "p":
                flow += [Paragraph(block[1], style("body")), Spacer(1, 6)]
                hparts.append(f"<p>{block[1]}</p>")
            elif kind == "table":
                table_number += 1
                caption, headers, rows, widths = block[1:]
                label = f"Table {table_number}. {caption}"
                flow += [Paragraph(label, style("caption", 8, 10)), Spacer(1, 4)]
                cells = [[Paragraph(str(v), ParagraphStyle("cell", parent=style("cellbase", 8.2, 10.4),
                         textColor=colors.white if i == 0 else INK)) for v in row] for i, row in enumerate([headers]+rows)]
                widths = [w*CONTENT/sum(widths) for w in widths]
                table = Table(cells, colWidths=widths, hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), TEAL), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LINEBELOW", (0, -1), (-1, -1), .4, colors.HexColor("#B9D5D4"))]))
                flow += [table, Spacer(1, 7)]
                hparts.append(f"<div class='caption'>{label}</div><table><thead><tr>"+"".join(f"<th>{x}</th>" for x in headers)+
                              "</tr></thead><tbody>"+"".join("<tr>"+"".join(f"<td>{x}</td>" for x in row)+"</tr>" for row in rows)+"</tbody></table>")
            elif kind == "diagram":
                figure_number += 1
                flow += [Diagram(block[1], figure_number), Spacer(1, 7)]
                text = ("User message -> AI extraction -> code scope resolution -> user confirmation -> stored ledger -> "
                        "AI compaction/planning -> code guard -> approval/execution -> reply") if block[1] == "workflow" else (
                        "Streamlit -> FastAPI -> AI modules -> Ollama; deterministic resolver/guard/scheduler -> SQLite; "
                        "scheduler -> ntfy (generic alerts only)")
                hparts.append(f"<div class='diagram'><b>Figure {figure_number}.</b> {text}</div>")
            elif kind == "canvas":
                table_number += 1
                flow += [Paragraph(f"Table {table_number}. Lean Canvas - Anchor", style("canvascaption", 16, 20)), Spacer(1, 16)]
                cards = [Paragraph(f"<font color='#007F80'><b>{name}</b></font><br/><br/>{text}", style("canvas", 10, 14)) for name, text in block[1]]
                grid = Table([cards[i:i+3] for i in range(0, len(cards), 3)], colWidths=[CONTENT/3]*3, rowHeights=[205]*3)
                grid.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#B9D5D4")),
                    ("INNERGRID", (0, 0), (-1, -1), .5, colors.HexColor("#B9D5D4")),
                    ("BACKGROUND", (0, 0), (-1, -1), PALE), ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12), ("TOPPADDING", (0, 0), (-1, -1), 12)]))
                flow += [grid, Spacer(1, 14)]
                hparts.append("<div class='canvas'>"+"".join(f"<article><h3>{name}</h3>{text}</article>" for name, text in block[1])+"</div>")
            elif kind == "references":
                for ref in block[1]:
                    label = f"[{ref['id']}] "
                    label += (ref.get("authors", "") + ". ") if ref.get("authors") else ""
                    label += ref["title"] + ". "
                    if "year" in ref:
                        label += f"{ref['year']}. {ref['venue']}. "
                    url = ref["url"]
                    # Short visible host/identifier preserves useful clickable references.
                    visible = url.removeprefix("https://")
                    value = html.escape(label) + f'<link href="{html.escape(url, quote=True)}" color="#007F80">{html.escape(visible)}</link>'
                    flow += [Paragraph(value, style("reference", 7.8, 9.7)), Spacer(1, 4)]
                    hparts.append(f"<p class='reference'>{html.escape(label)}<a href='{html.escape(url, quote=True)}'>{html.escape(visible)}</a></p>")
        sizes = [f.wrap(CONTENT, 2000)[1] for f in flow]
        total = sum(sizes)
        scale = min(1, (TOP-BOTTOM)/total)
        if scale < .85:
            raise ValueError(f"Page {page_index} needs editorial shortening (scale {scale:.3f})")
        c.setFillColor(TEAL)
        c.rect(LEFT, HEIGHT-30, 23, 3, stroke=0, fill=1)
        c.setFillColor(MUTED)
        c.setFont("Body", 7.5)
        c.drawString(LEFT+31, HEIGHT-30, "ANCHOR / GENERATIVE AI PRODUCT PROPOSAL")
        c.drawRightString(WIDTH-45, 26, f"R&D PRODUCT  |  {page_index:02d}")
        c.setStrokeColor(colors.HexColor("#D8E3E5"))
        c.line(LEFT, 40, WIDTH-45, 40)
        c.saveState()
        c.translate(LEFT, TOP)
        c.scale(scale, scale)
        y = 0
        for f, height in zip(flow, sizes, strict=True):
            y -= height
            f.drawOn(c, 0, y)
        c.restoreState()
        c.showPage()
        layout.append({"page": page_index, "content_height_pt": total, "scale": scale})
        html_pages.append("<section>"+"\n".join(hparts)+"</section>")
    c.save()
    css = """body{margin:0;background:#e8eef0;color:#18333e;font:15px/1.5 Arial,sans-serif}main{max-width:900px;margin:auto}section{background:white;margin:20px 0;padding:44px}h1{font-size:52px;margin:0;color:#007f80}h2,h3{color:#007f80}h2{font-size:21px}.subtitle{font-size:23px}table{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0 22px}th{background:#007f80;color:white;text-align:left}td,th{padding:9px;vertical-align:top}tr:nth-child(even){background:#eaf4f3}.caption{font-size:12px;color:#556a74}.diagram{padding:20px;background:#eaf4f3}.canvas{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:#b9d5d4}.canvas article{padding:18px;background:#eaf4f3}.reference{font-size:12px}a{color:#007f80;overflow-wrap:anywhere}@media print{body{background:white}section{page-break-after:always;margin:0;padding:0}main{max-width:none}}"""
    (OUT / "Anchor_Proposal.html").write_text("<!doctype html><html lang='en'><meta charset='utf-8'><title>Anchor proposal</title><style>"+css+"</style><main>"+"\n".join(html_pages)+"</main></html>", encoding="utf-8", newline="\n")
    reader = PdfReader(pdf)
    text = "\n".join(p.extract_text() for p in reader.pages)
    headings = [b[1] for page in pages for b in page if b[0] == "h"]
    report = {"built_at": datetime.now(timezone.utc).isoformat(), "pages": len(reader.pages),
              "within_official_page_range": 4 <= len(reader.pages) <= 8,
              "headings_present": {h: h in text for h in headings}, "numbered_sections": len(headings),
              "research_references": sum(isinstance(r["id"], int) for r in refs), "tables": table_number,
              "figures": figure_number, "layout": layout, "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
              "visual_qa": "Required separately after rendering; not certified by this script"}
    assert report["within_official_page_range"] and all(report["headings_present"].values()) and len(headings) == 13
    (ROOT / "results/proposal_build.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
