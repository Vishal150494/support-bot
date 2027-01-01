"""Render documents using the approved designs in docs/design/reference_export.py."""

import csv
import io
import re
from html import escape
from pathlib import Path

from docx import Document as WordDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from fpdf import FPDF, FontFace
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pptx import Presentation
from pptx.dml.color import RGBColor as SlideColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as SLIDE_RELATIONSHIP
from pptx.util import Inches
from pptx.util import Pt as SlidePt

FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
INK, MUTED, ACCENT, RULE, TINT = (27, 36, 48), (96, 108, 122), (14, 92, 99), (213, 220, 226), (240, 246, 246)
NOTICE = "General information from the sources listed. Not investment advice."
PUBLISHERS = {"zerodha": "Zerodha", "amfi": "AMFI", "sebi": "SEBI"}
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
THEME = SLIDE_RELATIONSHIP.THEME
NUMBER = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)")


def clean(value: str) -> str:
    return CONTROLS.sub("", value)


class Sources:
    """Numbers each source once, in the order it is first cited."""

    def __init__(self, document):
        self.items = {}
        for section in document.sections:
            for item in [*section.paragraphs, *(section.table.rows if section.table else [])]:
                for citation in item.citations:
                    self.items.setdefault(citation.url, (len(self.items) + 1, citation))

    def numbers(self, citations) -> list[int]:
        return sorted({self.items[citation.url][0] for citation in citations})

    def table(self, table) -> list[int]:
        return self.numbers([citation for row in table.rows for citation in row.citations])

    def listed(self):
        for url, (number, citation) in self.items.items():
            yield number, clean(citation.title), url, PUBLISHERS.get(citation.source_domain, citation.source_domain)


def kind(paragraph) -> str:
    return getattr(paragraph, "kind", "text")


def label(paragraph) -> str:
    return clean(getattr(paragraph, "label", "")).strip().rstrip(":")


def plain(paragraph) -> str:
    return f"{label(paragraph)}: {clean(paragraph.text)}" if label(paragraph) else clean(paragraph.text)


def numeric(table, column: int) -> bool:
    return all(NUMBER.fullmatch(row.cells[column].strip()) for row in table.rows)


def shares(table) -> list[float]:
    """Column widths as shares of the table, wider for longer text."""
    weights = []
    for index, column in enumerate(table.columns):
        cells = [column, *(row.cells[index] for row in table.rows)]
        word = max(len(part) for cell in cells for part in cell.split() or [""])
        weights.append(max(min(max(map(len, cells)), 34), word + 4, 9))
    return [weight / sum(weights) for weight in weights]


# PDF

class _Pdf(FPDF):
    def footer(self):
        self.set_y(-15)
        self.set_draw_color(*RULE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("Plex", size=8)
        self.set_text_color(*MUTED)
        self.cell(130, 5, NOTICE)
        self.cell(0, 5, f"Page {self.page_no()} of {{nb}}", align="R")


def pdf(document) -> bytes:
    page = _Pdf()
    page.c_margin = 0
    page.set_margins(22, 20, 22)
    page.set_auto_page_break(True, 24)
    page.set_title(clean(document.title))
    page.add_font("Plex", fname=FONTS / "IBMPlexSans-Regular.ttf")
    page.add_font("Plex", "B", FONTS / "IBMPlexSans-SemiBold.ttf")
    page.add_font("Fallback", fname=FONTS / "DejaVuSans.ttf")
    page.set_fallback_fonts(["Fallback"], exact_match=False)
    page.add_page()
    left, width = page.l_margin, page.epw
    sources = Sources(document)
    links = {number: page.add_link() for number, *_ in sources.listed()}

    def style(size, color=INK, bold=False):
        page.set_font("Plex", "B" if bold else "", size)
        page.set_text_color(*color)

    def block(text, height):
        page.multi_cell(width, height, clean(text), align="L", new_x="LMARGIN", new_y="NEXT")

    def references(numbers):
        style(8, ACCENT, True)
        for number in numbers:
            text = f"\u00a0[{number}]"
            # Never split a citation across two lines.
            if page.get_x() + page.get_string_width(text) > page.w - page.r_margin:
                page.ln(5.6)
            page.write(5.6, text, link=links[number])

    style(23, bold=True)
    block(document.title, 9.5)
    page.ln(3)

    for section in document.sections:
        if page.will_page_break(30):
            page.add_page()
        page.ln(5)
        style(14, ACCENT, True)
        page.start_section(clean(section.heading))
        block(section.heading, 7)
        page.ln(1.5)
        step, previous = 0, None
        for paragraph in section.paragraphs:
            current = kind(paragraph)
            step = step + 1 if current == "step" else 0
            if previous:
                page.ln(1.2 if current == previous != "text" else 2.4)
            if page.will_page_break(13):
                page.add_page()
            if current != "text":
                style(10.5, ACCENT, True)
                page.cell(7, 5.6, f"{step}." if current == "step" else "•")
                page.set_left_margin(left + 7)
            if label(paragraph):
                style(10.5, bold=True)
                page.write(5.6, f"{label(paragraph)}: ")
            style(10.5)
            page.write(5.6, clean(paragraph.text))
            references(sources.numbers(paragraph.citations))
            page.ln(5.6)
            page.set_left_margin(left)
            page.set_x(left)
            previous = current
        if section.table:
            table = section.table
            page.ln(3)
            page.set_draw_color(*RULE)
            style(9.5)
            with page.table(
                text_align=["RIGHT" if numeric(table, i) else "LEFT" for i in range(len(table.columns))],
                col_widths=shares(table), line_height=5.2, padding=(2, 2.5), borders_layout="HORIZONTAL_LINES",
                headings_style=FontFace(emphasis="BOLD", color=ACCENT, fill_color=TINT),
            ) as grid:
                for cells in [table.columns, *(row.cells for row in table.rows)]:
                    grid.row([clean(cell) for cell in cells])
            page.set_x(left)
            page.ln(1.5)
            style(8.5, MUTED)
            page.write(5, "Table source:")
            references(sources.table(table))
            page.ln(5)

    if page.will_page_break(30):
        page.add_page()
    page.ln(9)
    style(11.5, bold=True)
    page.start_section("Sources")
    block("Sources", 6)
    page.ln(1.5)
    for number, title, url, publisher in sources.listed():
        if page.will_page_break(12):
            page.add_page()
        page.set_link(links[number], y=page.get_y(), page=page.page_no())
        style(9, ACCENT, True)
        page.cell(9, 5, f"[{number}]")
        page.set_left_margin(left + 9)
        style(9)
        page.write(5, title, link=url)
        style(9, MUTED)
        page.write(5, f"  {publisher}")
        page.ln(6.2)
        page.set_left_margin(left)
        page.set_x(left)
    return bytes(page.output())


# Word

def _word_link(paragraph, text, url):
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True))
    run = paragraph.add_run(text)
    run.font.color.rgb = RGBColor(*ACCENT)
    link.append(run._r)
    paragraph._p.append(link)


def _restart_numbering(word, paragraph, state):
    """Give each list of steps its own numbering, starting at 1."""
    numbering = word.part.numbering_part.numbering_definitions._numbering
    if state["num"] is None:
        base = word.styles["List Number"]._element.pPr.numPr.numId.val
        abstract = numbering.num_having_numId(base).abstractNumId.val
        num = numbering.add_num(abstract)
        num.add_lvlOverride(ilvl=0).add_startOverride(1)
        state["num"] = num.numId
    properties = paragraph._p.get_or_add_pPr().get_or_add_numPr()
    properties.get_or_add_ilvl().val = 0
    properties.get_or_add_numId().val = state["num"]


def word(document) -> bytes:
    output = WordDocument()
    page = output.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.left_margin = page.right_margin = Cm(2.3)
    page.top_margin = page.bottom_margin = Cm(2.2)
    for name, size, color, before, after in (
        ("Normal", 11, INK, 0, 7), ("Title", 24, INK, 0, 10), ("Heading 1", 15, ACCENT, 18, 5),
        ("List Bullet", 11, INK, 0, 4), ("List Number", 11, INK, 0, 4),
    ):
        style = output.styles[name]
        style.font.name, style.font.size, style.font.color.rgb = "Calibri", Pt(size), RGBColor(*color)
        style.font.bold = name in ("Title", "Heading 1")
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in list(fonts.attrib):
            if "Theme" in attribute:
                del fonts.attrib[attribute]
        for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(attribute), "Calibri")
        style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(before), Pt(after)
        style.paragraph_format.line_spacing = 1.15
    output.core_properties.title = clean(document.title)
    border = output.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if border is not None:
        border.getparent().remove(border)
    sources = Sources(document)

    def references(paragraph, numbers):
        for number in numbers:
            run = paragraph.add_run(f"\u00a0[{number}]")
            run.font.size, run.font.bold, run.font.color.rgb = Pt(8), True, RGBColor(*ACCENT)

    output.add_heading(clean(document.title), 0)
    for section in document.sections:
        output.add_heading(clean(section.heading), 1)
        state = {"num": None}
        for paragraph in section.paragraphs:
            current = kind(paragraph)
            line = output.add_paragraph(
                style={"bullet": "List Bullet", "figure": "List Bullet", "step": "List Number"}.get(current))
            if label(paragraph):
                line.add_run(f"{label(paragraph)}: ").bold = True
            line.add_run(clean(paragraph.text))
            if current == "step":
                _restart_numbering(output, line, state)
            else:
                state["num"] = None
            references(line, sources.numbers(paragraph.citations))
        if section.table:
            table = section.table
            grid = output.add_table(rows=0, cols=len(table.columns), style="Table Grid")
            grid.autofit = False
            room = page.page_width - page.left_margin - page.right_margin
            widths = [int(room * share) for share in shares(table)]
            for column, width in zip(grid.columns, widths, strict=True):
                column.width = width
            for index, cells in enumerate([table.columns, *(row.cells for row in table.rows)]):
                row = grid.add_row()
                for column, (cell, value) in enumerate(zip(row.cells, cells, strict=True)):
                    cell.width = widths[column]
                    line = cell.paragraphs[0]
                    line.paragraph_format.space_before = line.paragraph_format.space_after = Pt(4)
                    if numeric(table, column):
                        line.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    run = line.add_run(clean(value))
                    if index == 0:
                        run.font.bold, run.font.color.rgb = True, RGBColor(*ACCENT)
                        shade = OxmlElement("w:shd")
                        shade.set(qn("w:val"), "clear")
                        shade.set(qn("w:fill"), "%02X%02X%02X" % TINT)
                        cell._tc.get_or_add_tcPr().append(shade)
                if index == 0:
                    repeat = OxmlElement("w:tblHeader")
                    row._tr.get_or_add_trPr().append(repeat)
            note = output.add_paragraph("Table source:")
            note.paragraph_format.space_before = Pt(5)
            note.runs[0].font.size, note.runs[0].font.color.rgb = Pt(9), RGBColor(*MUTED)
            references(note, sources.table(table))
    for grid in output.tables:
        borders = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            line = OxmlElement(f"w:{edge}")
            line.set(qn("w:val"), "single" if edge in ("top", "bottom", "insideH") else "nil")
            line.set(qn("w:sz"), "4")
            line.set(qn("w:color"), "%02X%02X%02X" % RULE)
            borders.append(line)
        grid._tbl.tblPr.append(borders)
    output.add_heading("Sources", 1)
    for number, title, url, publisher in sources.listed():
        line = output.add_paragraph(f"[{number}] ")
        _word_link(line, title, url)
        line.add_run(f"  {publisher}").font.color.rgb = RGBColor(*MUTED)
    footer = page.footer.paragraphs[0]
    run = footer.add_run(NOTICE)
    run.font.size, run.font.color.rgb = Pt(8.5), RGBColor(*MUTED)
    stream = io.BytesIO()
    output.save(stream)
    return stream.getvalue()


# PowerPoint. The layouts are described in src/documents/guides/pptx.md.

LEFT, WIDE, TOP = 0.75, 11.83, 0.75
COLUMN, COLUMN_WIDTH = 5.2, 7.38


def qn_a(tag):
    return "{http://schemas.openxmlformats.org/drawingml/2006/main}" + tag


def _list_style(paragraph, current, start):
    """Use PowerPoint's own bullets and numbers."""
    properties = paragraph._p.get_or_add_pPr()

    def add(tag, **attributes):
        element = properties.makeelement(qn_a(tag), attributes)
        properties.append(element)
        return element

    if current == "text":
        add("buNone")
        return
    properties.set("marL", "457200")
    properties.set("indent", "-457200")
    color = add("buClr")
    color.append(color.makeelement(qn_a("srgbClr"), {"val": "%02X%02X%02X" % ACCENT}))
    if current == "step":
        add("buFont", typeface="Calibri")
        add("buAutoNum", type="arabicPeriod", startAt=str(start))
    else:
        add("buFont", typeface="Arial")
        add("buChar", char="•")


def _lines(text, width, size) -> int:
    """Estimated number of lines, rounded up."""
    room = max(int(width * 72 / (size * 0.52)), 1)
    used, count = 0, 1
    for word in text.split():
        if used and used + 1 + len(word) > room:
            used, count = 0, count + 1
        used += len(word) + (1 if used else 0)
        count += (used - 1) // room
        used = (used - 1) % room + 1
    return count


def _text_height(text, width, size) -> float:
    return _lines(text, width, size) * size * 1.2 / 72


def _flow_groups(paragraphs, room=5.5, most=6):
    """Split running text and lists so that no slide is crowded."""
    group, used = [], 0
    for paragraph in paragraphs:
        height = _text_height(plain(paragraph), COLUMN_WIDTH - 0.5, 22) + 0.2
        if group and (len(group) == most or used + height > room):
            yield group
            group, used = [], 0
        group.append(paragraph)
        used += height
    if group:
        yield group


def _fitting_size(paragraphs) -> int:
    """Larger type for a slide with little text."""
    for size in (36, 32, 28, 24):
        height = sum(_text_height(plain(p), COLUMN_WIDTH - (kind(p) != "text") * 0.5, size) + 0.2 for p in paragraphs)
        if height <= (3.6 if size > 28 else 4.8):
            return size
    return 22


def _row_height(cells, widths) -> float:
    return 0.18 + max(_text_height(cell, width - 0.2, 16) for cell, width in zip(cells, widths, strict=True))


def _table_groups(table, widths, room, later_room):
    """Split the rows so that every slide's table fits."""
    header = _row_height(table.columns, widths)
    group, size = [], header
    for row in table.rows:
        height = _row_height(row.cells, widths)
        if group and size + height > room:
            yield group
            group, size, room = [], header, later_room
        group.append(row)
        size += height
    if group:
        yield group


def _layouts(paragraphs):
    """Split a section into ("figures" | "comparison" | "flow", paragraphs) parts."""
    parts = []
    for paragraph in paragraphs:
        name = "flow"
        if label(paragraph):
            name = {"figure": "figures", "bullet": "comparison"}.get(kind(paragraph), "flow")
        if parts and parts[-1][0] == name:
            parts[-1][1].append(paragraph)
        else:
            parts.append((name, [paragraph]))
    for index, (name, items) in enumerate(parts):
        most = {"figures": 3, "comparison": 4}.get(name, 0)
        longest = max(len(label(item)) for item in items)
        fits = len(items) <= most and all(len(item.text) <= 200 for item in items)
        if name == "figures":
            fits = fits and longest <= 10
        elif name == "comparison":
            fits = fits and len(items) >= 2 and longest <= 64 // len(items)
        if not fits:
            parts[index] = ("flow", items)
    joined = []
    for name, items in parts:
        if name == "flow" and joined and joined[-1][0] == "flow":
            joined[-1][1].extend(items)
        else:
            joined.append((name, items))
    return joined


def _is_intro(items) -> bool:
    return len(items) == 1 and kind(items[0]) == "text" and len(plain(items[0])) <= 170


def slides(document) -> bytes:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    deck.core_properties.title = clean(document.title)
    theme = deck.slide_master.part.part_related_by(THEME)
    accent = b"%02X%02X%02X" % ACCENT
    for name in (b"hlink", b"folHlink"):
        theme._blob = re.sub(rb"(<a:%s><a:srgbClr val=\")[0-9A-F]{6}" % name, rb"\g<1>" + accent, theme._blob)
    title_only = deck.slide_layouts[5]
    sources = Sources(document)
    listed = list(sources.listed())

    def run(paragraph, text, size, color=INK, bold=False):
        part = paragraph.add_run()
        part.text = clean(text)
        part.font.name, part.font.size, part.font.bold = "Calibri", SlidePt(size), bold
        part.font.color.rgb = SlideColor(*color)
        return part

    def box(slide, left, top, width, height):
        frame = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height)).text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        return frame

    def title(slide, text, size, color, top, width, height, anchor=MSO_ANCHOR.TOP):
        shape = slide.shapes.title
        shape.left, shape.top, shape.width, shape.height = Inches(LEFT), Inches(top), Inches(width), Inches(height)
        frame = shape.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = anchor
        frame.paragraphs[0].alignment = PP_ALIGN.LEFT
        frame.paragraphs[0].line_spacing = 0.95
        run(frame.paragraphs[0], text, size, color, True)

    def references(line, citations):
        for number in sources.numbers(citations):
            run(line, f"\u00a0[{number}]", 13, ACCENT, True)

    def content(heading, wide=False):
        """Return a new slide and the height where its content starts."""
        slide = deck.slides.add_slide(title_only)
        height = _text_height(heading, WIDE, 30) if wide else 5.6
        title(slide, heading, 30, INK, TOP, WIDE if wide else 3.9, height)
        run(box(slide, LEFT, 6.9, 10, 0.3).paragraphs[0], NOTICE, 11, MUTED)
        number = box(slide, 11.58, 6.9, 1, 0.3).paragraphs[0]
        number.alignment = PP_ALIGN.RIGHT
        run(number, str(len(deck.slides)), 11, MUTED)
        return slide, TOP + height + 0.3 if wide else TOP

    def paragraphs(frame, items, size, step=0):
        for index, paragraph in enumerate(items):
            line = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            current = kind(paragraph)
            step = step + 1 if current == "step" else 0
            _list_style(line, current, step)
            line.space_after = SlidePt(14)
            if label(paragraph):
                run(line, f"{label(paragraph)}: ", size, INK, True)
            run(line, paragraph.text, size)
            references(line, paragraph.citations)
        return step

    def columns(slide, items, top, name):
        """Set two to four items side by side, balanced between the title and the footer."""
        gap = 0.6
        count = max(len(items), 2)
        width = (WIDE - gap * (count - 1)) / count
        longest = max(len(label(item)) for item in items)
        most = 110 if name == "figures" else 34
        size = min(most, int(width * 72 / (longest * 0.56)))
        text = 24 if count < 4 else 20
        space = 0.1 if name == "figures" else 0.2
        head = size * 1.2 / 72
        used = head + space + max(_text_height(item.text, width, text) for item in items)
        top += max((6.4 - top - used) * 0.4, 0)
        for index, item in enumerate(items):
            left = LEFT + index * (width + gap)
            run(box(slide, left, top, width, head).paragraphs[0], label(item), size, ACCENT, True)
            line = box(slide, left, top + head + space, width, used - head - space).paragraphs[0]
            run(line, item.text, text)
            references(line, item.citations)

    def grid(slide, table, rows, widths, top):
        heights = [_row_height(cells, widths) for cells in [table.columns, *(row.cells for row in rows)]]
        native = slide.shapes.add_table(
            len(heights), len(widths), Inches(LEFT), Inches(top), Inches(WIDE), Inches(sum(heights))).table
        for column, width in zip(native.columns, widths, strict=True):
            column.width = Inches(width)
        for index, cells in enumerate([table.columns, *(row.cells for row in rows)]):
            native.rows[index].height = Inches(heights[index])
            for column, value in enumerate(cells):
                cell = native.cell(index, column)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = SlideColor(*(TINT if index == 0 else (255, 255, 255)))
                line = cell.text_frame.paragraphs[0]
                line.alignment = PP_ALIGN.RIGHT if numeric(table, column) else PP_ALIGN.LEFT
                run(line, value, 16, ACCENT if index == 0 else INK, index == 0)
        line = box(slide, LEFT + 0.1, top + sum(heights) + 0.12, WIDE, 0.3).paragraphs[0]
        run(line, "Table source:", 13, MUTED)
        references(line, [citation for row in rows for citation in row.citations])

    cover = deck.slides.add_slide(title_only)
    cover.background.fill.solid()
    cover.background.fill.fore_color.rgb = SlideColor(*ACCENT)
    title(cover, document.title, 48, (255, 255, 255), 1.6, 10.5, 4.0, MSO_ANCHOR.BOTTOM)
    publishers = list(dict.fromkeys(publisher for *_, publisher in listed))
    run(box(cover, LEFT, 5.95, 10.5, 0.4).paragraphs[0], "Sources: " + ", ".join(publishers), 20, (214, 232, 233))

    for section in document.sections:
        heading = section.heading
        parts = _layouts(section.paragraphs)
        if section.table:
            parts.append(("table", section.table))
        intro = None
        for index, (name, items) in enumerate(parts):
            following = parts[index + 1][0] if index + 1 < len(parts) else "flow"
            if name == "flow" and following != "flow" and _is_intro(items):
                intro = items
                continue
            if name == "flow":
                step = 0
                groups = list(_flow_groups(items))
                for group in groups:
                    slide, top = content(heading)
                    size = _fitting_size(group) if len(groups) == 1 else 22
                    # Line up the first line of text with the first line of the title.
                    step = paragraphs(box(slide, COLUMN, top + (30 - size) * 0.0125, COLUMN_WIDTH, 5.7), group, size, step)
                    heading = f"{section.heading} (continued)"
                continue
            slide, top = content(heading, wide=True)
            heading = f"{section.heading} (continued)"
            if intro:
                paragraphs(box(slide, LEFT, top, WIDE, 0.8), intro, 20)
                top += _text_height(plain(intro[0]), WIDE, 20) + 0.35
                intro = None
            if name == "table":
                widths = [WIDE * share for share in shares(items)]
                later = TOP + _text_height(heading, WIDE, 30) + 0.3
                for number, rows in enumerate(_table_groups(items, widths, 6.2 - top, 6.2 - later)):
                    if number:
                        slide, top = content(heading, wide=True)
                    grid(slide, items, rows, widths, top)
            else:
                columns(slide, items, top, name)

    for start in range(0, len(listed), 9):
        slide, top = content("Sources" if start == 0 else "Sources (continued)")
        frame = box(slide, COLUMN, top, COLUMN_WIDTH, 5.7)
        for index, (number, name, url, publisher) in enumerate(listed[start:start + 9]):
            line = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            line.space_after = SlidePt(8)
            run(line, f"[{number}]  ", 16, ACCENT, True)
            run(line, name, 16).hyperlink.address = url
            run(line, f"  {publisher}", 16, MUTED)
    stream = io.BytesIO()
    deck.save(stream)
    return stream.getvalue()


# Spreadsheets and Markdown

def safe(value: str) -> str:
    """Stop text from running as a formula. Plain numbers stay unchanged."""
    value = clean(value)
    if value.lstrip()[:1] in ("=", "+", "-", "@") or value[:1] in ("\t", "\r"):
        return value if NUMBER.fullmatch(value) else "'" + value
    return value


def _urls(citations) -> str:
    return " ".join(dict.fromkeys(citation.url for citation in citations))


def _notes(document):
    yield ["Section", "Text", "Source"]
    for section in document.sections:
        for paragraph in section.paragraphs:
            yield [section.heading, plain(paragraph), _urls(paragraph.citations)]


def _data(table):
    yield [*table.columns, "Source"]
    for row in table.rows:
        yield [*row.cells, _urls(row.citations)]


def comma_separated(document) -> bytes:
    """Only the tables, ready for calculations. Without a table, the text with its sources."""
    tables = [list(_data(section.table)) for section in document.sections if section.table]
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    for index, rows in enumerate(tables or [list(_notes(document))]):
        if index:
            writer.writerow([])
        writer.writerows([safe(cell) for cell in row] for row in rows)
    return text.getvalue().encode("utf-8-sig")


def workbook(document) -> bytes:
    book = Workbook()
    book.remove(book.active)
    used = set()

    def sheet(name, rows):
        name = re.sub(r"[\[\]:*?/\\']", " ", clean(name)).strip()[:28] or "Data"
        label, count = name, 1
        while label.casefold() in used:
            count += 1
            label = f"{name[:25]} {count}"
        used.add(label.casefold())
        page = book.create_sheet(label)
        for row in rows:
            page.append([
                (float(cell) if "." in cell else int(cell)) if NUMBER.fullmatch(cell.strip()) else safe(cell)
                for cell in row])
        page.freeze_panes = "A2"
        for cell in page[1]:
            cell.font = Font(bold=True, color="%02X%02X%02X" % ACCENT)
            cell.fill = PatternFill("solid", fgColor="%02X%02X%02X" % TINT)
        for column in page.columns:
            longest = max(len(str(cell.value or "")) for cell in column)
            page.column_dimensions[column[0].column_letter].width = min(max(longest + 2, 12), 60)
            for cell in column:
                cell.alignment = Alignment(wrap_text=True, vertical="top")

    for section in document.sections:
        if section.table:
            sheet(section.heading, _data(section.table))
    notes = list(_notes(document))
    if len(notes) > 1:
        sheet("Notes", notes)
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()


def _md(value: str) -> str:
    return re.sub(r"([\\`*_\[\]#!|~])", r"\\\1", escape(" ".join(clean(value).split()), quote=False))


def markdown(document) -> bytes:
    sources = Sources(document)

    def references(numbers):
        return "".join(f" \\[{number}\\]" for number in numbers)

    lines = [f"# {_md(document.title)}"]
    for section in document.sections:
        lines += ["", f"## {_md(section.heading)}"]
        previous = None
        for paragraph in section.paragraphs:
            current = kind(paragraph)
            if current == "text" or current != previous:
                lines.append("")
            mark = {"text": "", "bullet": "- ", "figure": "- ", "step": "1. "}[current]
            lead = f"**{_md(label(paragraph))}:** " if label(paragraph) else ""
            lines.append(mark + lead + _md(paragraph.text) + references(sources.numbers(paragraph.citations)))
            previous = current
        if section.table:
            table = section.table
            lines += ["", "| " + " | ".join(map(_md, table.columns)) + " |", "|" + " --- |" * len(table.columns)]
            lines += ["| " + " | ".join(map(_md, row.cells)) + " |" for row in table.rows]
            lines += ["", "Table source:" + references(sources.table(table))]
    lines += ["", "## Sources", ""]
    lines += [f"{number}. [{_md(title)}](<{url}>), {publisher}" for number, title, url, publisher in sources.listed()]
    return ("\n".join([*lines, "", NOTICE]) + "\n").encode("utf-8")


def export(document, format: str) -> bytes:
    makers = {"pdf": pdf, "docx": word, "pptx": slides, "xlsx": workbook, "csv": comma_separated, "md": markdown}
    if format not in makers:
        raise ValueError("Unsupported document format")
    return makers[format](document)
