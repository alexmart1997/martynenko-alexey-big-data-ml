"""Структура DOCX и оформление таблиц, ссылок и иллюстраций отчёта."""

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.opc.constants import RELATIONSHIP_TYPE as Rel
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

FONT = "Times New Roman"


def element(tag, **attrs):
    obj = OxmlElement("w:" + tag)
    for attr, value in attrs.items():
        obj.set(qn("w:" + attr), str(value))
    return obj


def link(p, label, url):
    rel = p.part.relate_to(url, Rel.HYPERLINK, is_external=True)
    tag = element("hyperlink")
    tag.set(qn("r:id"), rel)
    run = p.add_run(label)
    run.font.color.rgb = RGBColor.from_string("005F74")
    run.underline = True
    tag.append(run._r)
    p._p.append(tag)


def style(doc, name, size, before=0, after=6, color="000000", bold=False):
    s = doc.styles[name]
    s.font.name = FONT
    s.font.size = Pt(size)
    s.font.bold = bold
    s.font.italic = False
    s.font.color.rgb = RGBColor.from_string(color)
    for e in s.element.xpath(".//w:rFonts"):
        for k in list(e.attrib):
            if "theme" in k.lower():
                del e.attrib[k]
    for e in s.element.xpath(".//w:pBdr|.//w:rPr/w:spacing|.//w:rPr/w:kern"):
        e.getparent().remove(e)
    s.paragraph_format.line_spacing = 1.1
    s.paragraph_format.space_before = Pt(before)
    s.paragraph_format.space_after = Pt(after)


class Report:
    def __init__(self, title, author):
        self.doc = doc = Document()
        doc.core_properties.author = author
        doc.core_properties.title = title
        doc.core_properties.subject = (
            "Индивидуальный проект по машинному обучению на больших данных"
        )
        doc.core_properties.keywords = "Чикаго, Divvy, спрос, PySpark, CatBoost"
        doc.core_properties.comments = ""
        sec = doc.sections[0]
        sec.page_width, sec.page_height = Inches(8.5), Inches(11)
        sec.left_margin = sec.right_margin = Inches(1)
        sec.top_margin = sec.bottom_margin = Inches(1)
        sec.header_distance = sec.footer_distance = Inches(0.48)
        style(doc, "Normal", 12)
        style(doc, "Title", 19, bold=True)
        style(doc, "Heading 1", 15, before=10, bold=True)
        style(doc, "Heading 2", 13, before=9, bold=True)
        style(doc, "Caption", 10.5, after=7, color="394A5E")
        style(doc, "Footer", 10, after=0, color="394A5E")
        p = sec.footer.paragraphs[0]
        p.alignment = Align.CENTER
        p._p.append(element("fldSimple", instr="PAGE"))

    def section(self, text):
        heading = self.doc.add_paragraph(text, style="Heading 1")
        heading.paragraph_format.page_break_before = True
        heading.paragraph_format.space_before = Pt(0)

    def heading(self, text):
        self.doc.add_paragraph(text, style="Heading 2")

    def p(self, *parts, after=6, before=0, size=12, color=None):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(after)
        p.paragraph_format.space_before = Pt(before)
        for part in parts:
            if isinstance(part, tuple):
                link(p, *part)
            else:
                bold = part.startswith("**")
                r = p.add_run(part[2:] if bold else part)
                r.bold = bold
                r.font.size = Pt(size)
                if color:
                    r.font.color.rgb = RGBColor.from_string(color)
        return p

    def table(self, rows, widths, numeric=(), emph=(), pad=67, font=11):
        assert all(len(row) == len(widths) for row in rows)
        tab = self.doc.add_table(rows=len(rows), cols=len(widths))
        tab.alignment = WD_TABLE_ALIGNMENT.CENTER
        tab.autofit = False
        # Native column widths allow edits in Word without moving the right margin.
        for col, w in zip(tab.columns, widths):
            col.width = Inches(w * 6.5 / sum(widths))
            for cell in col.cells:
                cell.width = col.width
        edges = element("tblBorders")
        for edge in ("top", "bottom", "left", "right", "insideH", "insideV"):
            edges.append(element(edge, val="single", sz=4, color="D9D9D9"))
        tab._tbl.tblPr.append(edges)
        margins = element("tblCellMar")
        for name, val in (("top", pad), ("left", 90), ("bottom", pad), ("right", 90)):
            margins.append(element(name, w=val, type="dxa"))
        tab._tbl.tblPr.append(margins)
        for i, (row, values) in enumerate(zip(tab.rows, rows)):
            tr = row._tr.get_or_add_trPr()
            tr.append(element("cantSplit"))
            if i == 0:
                tr.append(element("tblHeader", val=1))
            for j, (cell, value) in enumerate(zip(row.cells, values)):
                bg = "244864" if not i else "F1F6FA" if i % 2 == 0 else "FFFFFF"
                cell._tc.get_or_add_tcPr().append(element("shd", fill=bg))
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.paragraph_format.keep_with_next = i == 0
                p.paragraph_format.line_spacing = 1.025
                p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
                p.alignment = Align.RIGHT if j in numeric else Align.LEFT
                r = p.add_run(str(value))
                r.font.name = FONT
                r.font.size = Pt(font)
                r.bold = i == 0 or i in emph
                r.font.color.rgb = RGBColor.from_string("FFFFFF" if not i else "18242F")
        return tab

    def figure(self, img, caption, width=6.22):
        p = self.doc.add_paragraph()
        p.alignment = Align.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1
        shape = p.add_run().add_picture(str(img), width=Inches(width))
        shape._inline.docPr.set("descr", caption)
        self.doc.add_paragraph(caption, style="Caption")
