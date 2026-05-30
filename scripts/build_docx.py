# /// script
# requires-python = ">=3.10"
# dependencies = ["python-docx>=1.1"]
# ///
"""Render a list of guiones into a single .docx that mirrors the client's
Google Doc layout: bold field labels (IDEA / REFERENCIA / FORMATO / LUGAR /
MATERIAL), the reference as a clickable hyperlink, and the script body with one
sentence per line. Each guion starts on a new page.

Usage:
  uv run build_docx.py --in guiones.json --out Guiones.docx

Input JSON (either a bare list or {"guiones": [...]}):
  [
    {"idea": "Nunca digas ...", "referencia": "https://...", "formato": "POV",
     "lugar": "", "material": "Fondo negro",
     "guion": "Linea uno.\nLinea dos.\n\nNuevo bloque."}
  ]

Inline **bold** markup is honored inside any value or in the body, so emphasis
from the original (lead words, numbers) can be preserved.
"""
import argparse
import json
import re

from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HYPERLINK_REL = (
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
)
BOLD_RE = re.compile(r"(\*\*.+?\*\*)")


def add_markup(paragraph, text):
    """Add text to a paragraph, turning **...** into bold runs."""
    for part in BOLD_RE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        else:
            paragraph.add_run(part)


def add_hyperlink(paragraph, url, text):
    part = paragraph.part
    r_id = part.relate_to(url, HYPERLINK_REL, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rpr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(underline)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def label_paragraph(doc, label, value=""):
    p = doc.add_paragraph()
    run = p.add_run(label)
    run.bold = True
    if value:
        p.add_run(" ")
        add_markup(p, value)
    return p


def render_guion(doc, g):
    label_paragraph(doc, "IDEA :", g.get("idea", ""))

    ref_p = doc.add_paragraph()
    ref_p.add_run("REFERENCIA :").bold = True
    url = (g.get("referencia") or "").strip()
    if url:
        add_hyperlink(doc.add_paragraph(), url, url)
    doc.add_paragraph()

    label_paragraph(doc, "FORMATO :", g.get("formato", ""))
    doc.add_paragraph()
    label_paragraph(doc, "LUGAR :", g.get("lugar", ""))
    label_paragraph(doc, "MATERIAL :", g.get("material", ""))
    doc.add_paragraph()

    for line in (g.get("guion") or "").split("\n"):
        para = doc.add_paragraph()
        if line.strip():
            add_markup(para, line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="infile", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(args.infile, encoding="utf-8") as fh:
        data = json.load(fh)
    guiones = data["guiones"] if isinstance(data, dict) else data
    if not guiones:
        raise SystemExit("ERROR: no guiones to render.")

    doc = Document()
    for i, g in enumerate(guiones):
        if i > 0:
            doc.add_page_break()
        render_guion(doc, g)
    doc.save(args.out)
    print(f"Wrote {len(guiones)} guion(es) to {args.out}")


if __name__ == "__main__":
    main()
