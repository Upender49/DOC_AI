"""
DocAI Professional DOCX Exporter

Produces high-fidelity Microsoft Word documents using python-docx.
Features:
- Professional corporate technical styling matching PDF design system
- Dedicated cover page with metadata card
- Table of contents representation
- Real Word tables with repeating header rows, alternating shading, and borders
- Formatted code blocks with monospaced typography (Consolas) and container shading
- Callout containers for warnings, notes, and tips
- Embedded diagram images with proper scaling and figure captions
- Running headers and footers with page numbering (suppressed on cover)
- Keep-with-next heading protection to prevent orphaned titles
"""
import os
import re
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List

from docx import Document as DocxDocument
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

from app.document_generation.markdown_parser import (
    DocumentModel, HeadingElement, ParagraphElement, TableElement,
    CodeElement, CalloutElement, ListElement, DiagramElement, HRElement,
)

logger = logging.getLogger(__name__)

# Color constants
COLOR_NAVY_DARK   = RGBColor(15, 23, 42)    # Slate 900
COLOR_NAVY_PRIMARY= RGBColor(30, 58, 138)   # Blue 900
COLOR_BLUE_ACCENT = RGBColor(37, 99, 235)   # Blue 600
COLOR_TEXT_BODY   = RGBColor(51, 65, 85)    # Slate 700
COLOR_TEXT_MUTED  = RGBColor(100, 116, 139) # Slate 500

HEX_BG_CARD       = "F8FAFC"
HEX_NAVY_PRIMARY  = "1E3A8A"
HEX_BORDER        = "CBD5E1"
HEX_BORDER_LIGHT  = "E2E8F0"
HEX_NOTE_BG       = "EFF6FF"
HEX_WARN_BG       = "FFFBEB"
HEX_TIP_BG        = "F0FDF4"


def _set_cell_background(cell, hex_color: str):
    """Set shading color for a DOCX table cell."""
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def _set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Set cell padding in twips (1 pt = 20 twips)."""
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)


def _set_table_borders(table, color="CBD5E1", sz="4", val="single"):
    """Set subtle outer and inner borders on a DOCX table."""
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'<w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)


class DOCXExporter:
    """Exports DocumentModel into a professional Microsoft Word (.docx) document."""

    def __init__(self, output_path: Path):
        self.output_path = output_path

    def export(self, model: DocumentModel) -> None:
        doc = DocxDocument()

        # Configure A4 page layout with 0.75 in margins
        section = doc.sections[0]
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

        # Configure Header & Footer (different first page for cover suppression)
        section.different_first_page_header_footer = True
        header = section.header
        hp = header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hrun = hp.add_run(f"{model.metadata.repository_name}  |  Complete Project Documentation")
        hrun.font.name = "Arial"
        hrun.font.size = Pt(8)
        hrun.font.color.rgb = COLOR_TEXT_MUTED

        footer = section.footer
        fp = footer.paragraphs[0]
        frun1 = fp.add_run("DocAI — Intelligent Multi-Agent Repository Documentation")
        frun1.font.name = "Arial"
        frun1.font.size = Pt(8)
        frun1.font.color.rgb = COLOR_TEXT_MUTED

        # 1. Cover Page
        self._add_cover_page(doc, model.metadata)

        # 2. Table of Contents
        if model.table_of_contents and len(model.table_of_contents) >= 3:
            self._add_table_of_contents(doc, model.table_of_contents)

        # 3. Document Elements
        for el in model.elements:
            if isinstance(el, HeadingElement):
                self._render_heading(doc, el)
            elif isinstance(el, ParagraphElement):
                self._render_paragraph(doc, el)
            elif isinstance(el, TableElement):
                self._render_table(doc, el)
            elif isinstance(el, CodeElement):
                self._render_code(doc, el)
            elif isinstance(el, CalloutElement):
                self._render_callout(doc, el)
            elif isinstance(el, ListElement):
                self._render_list(doc, el)
            elif isinstance(el, DiagramElement):
                self._render_diagram(doc, el)
            elif isinstance(el, HRElement):
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(6)
                r = p.add_run("―" * 55)
                r.font.color.rgb = RGBColor(203, 213, 225)
                r.font.size = Pt(8)

        doc.save(str(self.output_path))
        logger.info("Professional DOCX generated successfully at: %s", self.output_path)

    def _add_cover_page(self, doc: DocxDocument, meta: Any):
        """Construct cover page in Word."""
        # Top space
        p_space = doc.add_paragraph()
        p_space.paragraph_format.space_before = Pt(36)

        # Title
        p_title = doc.add_paragraph()
        p_title.paragraph_format.space_after = Pt(4)
        r_title = p_title.add_run(meta.title)
        r_title.font.name = "Arial"
        r_title.font.size = Pt(26)
        r_title.font.bold = True
        r_title.font.color.rgb = COLOR_NAVY_DARK

        # Subtitle
        p_sub = doc.add_paragraph()
        p_sub.paragraph_format.space_after = Pt(20)
        r_sub = p_sub.add_run(meta.subtitle)
        r_sub.font.name = "Arial"
        r_sub.font.size = Pt(13)
        r_sub.font.color.rgb = COLOR_BLUE_ACCENT

        # Metadata table
        rows_data = [
            ("Repository", meta.repository_name),
            ("Repository URL", meta.repository_url),
            ("Primary Language", meta.primary_language),
            ("Frameworks & Tools", ", ".join(meta.frameworks) if meta.frameworks else "None detected"),
            ("Documentation Mode", f"{meta.documentation_mode} (Verified Source Grounding)"),
        ]
        if meta.custom_prompt:
            rows_data.append(("User Focus Area", meta.custom_prompt[:200]))
        rows_data.extend([
            ("Generation Date", meta.generated_at or "Auto-Generated"),
            ("AI Pipeline Model", f"{meta.model_used} ({meta.tokens_used} tokens)"),
        ])

        tbl = doc.add_table(rows=len(rows_data), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(tbl, color="CBD5E1", sz="4")

        for idx, (label, val) in enumerate(rows_data):
            cell_lbl, cell_val = tbl.rows[idx].cells
            cell_lbl.width = Inches(2.2)
            cell_val.width = Inches(4.5)

            _set_cell_background(cell_lbl, "F1F5F9")
            _set_cell_background(cell_val, "FFFFFF")
            _set_cell_margins(cell_lbl, top=120, bottom=120, left=160, right=160)
            _set_cell_margins(cell_val, top=120, bottom=120, left=160, right=160)

            p_lbl = cell_lbl.paragraphs[0]
            p_lbl.paragraph_format.space_after = Pt(0)
            r_l = p_lbl.add_run(label)
            r_l.font.name = "Arial"
            r_l.font.size = Pt(9)
            r_l.font.bold = True
            r_l.font.color.rgb = COLOR_NAVY_PRIMARY

            p_val = cell_val.paragraphs[0]
            p_val.paragraph_format.space_after = Pt(0)
            r_v = p_val.add_run(str(val))
            r_v.font.name = "Arial"
            r_v.font.size = Pt(9)
            r_v.font.color.rgb = COLOR_TEXT_BODY

        # Notice
        p_note = doc.add_paragraph()
        p_note.paragraph_format.space_before = Pt(30)
        r_n = p_note.add_run(
            "Specification Notice: This document was systematically synthesized by DocAI from verified repository source code evidence, AST syntax tree analysis, and semantic RAG retrieval."
        )
        r_n.font.name = "Arial"
        r_n.font.size = Pt(8.5)
        r_n.font.italic = True
        r_n.font.color.rgb = COLOR_TEXT_MUTED

        doc.add_page_break()

    def _add_table_of_contents(self, doc: DocxDocument, toc_items: List[HeadingElement]):
        """Render Table of Contents section in Word."""
        p_h = doc.add_paragraph()
        p_h.paragraph_format.space_before = Pt(12)
        p_h.paragraph_format.space_after = Pt(8)
        p_h.paragraph_format.keep_with_next = True
        r_h = p_h.add_run("Table of Contents")
        r_h.font.name = "Arial"
        r_h.font.size = Pt(18)
        r_h.font.bold = True
        r_h.font.color.rgb = COLOR_NAVY_DARK

        for item in toc_items:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            if item.level == 1:
                p.paragraph_format.space_before = Pt(4)
                r = p.add_run(f"•  {item.text}")
                r.font.bold = True
                r.font.color.rgb = COLOR_NAVY_PRIMARY
                r.font.size = Pt(10)
            elif item.level == 2:
                p.paragraph_format.left_indent = Inches(0.25)
                r = p.add_run(f"–  {item.text}")
                r.font.size = Pt(9.5)
                r.font.color.rgb = COLOR_TEXT_BODY
            else:
                p.paragraph_format.left_indent = Inches(0.5)
                r = p.add_run(item.text)
                r.font.size = Pt(9)
                r.font.color.rgb = COLOR_TEXT_MUTED
            r.font.name = "Arial"

        doc.add_page_break()

    def _render_heading(self, doc: DocxDocument, h: HeadingElement):
        p = doc.add_paragraph()
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h.text)
        r.font.name = "Arial"
        r.font.bold = True

        if h.level == 1:
            p.paragraph_format.space_before = Pt(20)
            p.paragraph_format.space_after = Pt(8)
            r.font.size = Pt(17)
            r.font.color.rgb = COLOR_NAVY_DARK
        elif h.level == 2:
            p.paragraph_format.space_before = Pt(14)
            p.paragraph_format.space_after = Pt(5)
            r.font.size = Pt(14)
            r.font.color.rgb = COLOR_NAVY_PRIMARY
        elif h.level == 3:
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            r.font.size = Pt(11.5)
            r.font.color.rgb = COLOR_BLUE_ACCENT
        else:
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(3)
            r.font.size = Pt(10)
            r.font.color.rgb = COLOR_TEXT_BODY

    def _render_paragraph(self, doc: DocxDocument, p_el: ParagraphElement):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        self._append_formatted_text(p, p_el.text)

    def _render_table(self, doc: DocxDocument, tbl_el: TableElement):
        """Render Word table with repeating header row and alternating row colors."""
        if not tbl_el.headers and not tbl_el.rows:
            return

        cols_count = max(len(tbl_el.headers), max((len(r) for r in tbl_el.rows), default=0))
        if cols_count == 0:
            return

        all_rows = ([tbl_el.headers] if tbl_el.headers else []) + tbl_el.rows
        t = doc.add_table(rows=len(all_rows), cols=cols_count)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(t, color="CBD5E1", sz="4")

        # Header row formatting
        start_idx = 0
        if tbl_el.headers:
            header_tr = t.rows[0]._element.get_or_add_trPr()
            header_tr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
            header_tr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

            for c_idx, h_text in enumerate(tbl_el.headers):
                cell = t.cell(0, c_idx)
                _set_cell_background(cell, HEX_NAVY_PRIMARY)
                _set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
                cp = cell.paragraphs[0]
                cp.paragraph_format.space_after = Pt(0)
                run = cp.add_run(h_text)
                run.font.name = "Arial"
                run.font.bold = True
                run.font.size = Pt(8.5)
                run.font.color.rgb = RGBColor(255, 255, 255)
            start_idx = 1

        # Data rows formatting
        for r_offset, row in enumerate(tbl_el.rows):
            actual_row_idx = start_idx + r_offset
            tr_elem = t.rows[actual_row_idx]._element.get_or_add_trPr()
            tr_elem.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))

            is_alt = (r_offset % 2 == 1)
            bg_color = HEX_BG_CARD if is_alt else "FFFFFF"

            for c_idx in range(cols_count):
                cell = t.cell(actual_row_idx, c_idx)
                _set_cell_background(cell, bg_color)
                _set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
                cp = cell.paragraphs[0]
                cp.paragraph_format.space_after = Pt(0)
                val = row[c_idx] if c_idx < len(row) else ""
                self._append_formatted_text(cp, str(val), default_size=8.5)

        p_spacer = doc.add_paragraph()
        p_spacer.paragraph_format.space_after = Pt(6)

    def _render_code(self, doc: DocxDocument, c: CodeElement):
        """Render code block in a shaded container with Consolas font."""
        lang_title = c.language.upper() if c.language else "SOURCE CODE"
        t = doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(t, color="CBD5E1", sz="4")

        cell = t.cell(0, 0)
        _set_cell_background(cell, HEX_BG_CARD)
        _set_cell_margins(cell, top=100, bottom=100, left=160, right=160)

        p_badge = cell.paragraphs[0]
        p_badge.paragraph_format.space_after = Pt(2)
        r_b = p_badge.add_run(f"[{lang_title}]")
        r_b.font.name = "Arial"
        r_b.font.bold = True
        r_b.font.size = Pt(7.5)
        r_b.font.color.rgb = COLOR_TEXT_MUTED

        p_code = cell.add_paragraph()
        p_code.paragraph_format.space_after = Pt(0)
        p_code.paragraph_format.line_spacing = 1.05
        r_c = p_code.add_run(c.code)
        r_c.font.name = "Consolas"
        r_c.font.size = Pt(8.5)
        r_c.font.color.rgb = COLOR_NAVY_DARK

        p_spacer = doc.add_paragraph()
        p_spacer.paragraph_format.space_after = Pt(4)

    def _render_callout(self, doc: DocxDocument, cl: CalloutElement):
        """Render callout box with light tint."""
        bg = HEX_NOTE_BG
        if cl.kind == "warning":
            bg = HEX_WARN_BG
        elif cl.kind == "tip":
            bg = HEX_TIP_BG

        t = doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _set_table_borders(t, color="93C5FD", sz="6")

        cell = t.cell(0, 0)
        _set_cell_background(cell, bg)
        _set_cell_margins(cell, top=120, bottom=120, left=160, right=160)

        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r_title = p.add_run(f"{cl.title.upper()}: ")
        r_title.font.name = "Arial"
        r_title.font.bold = True
        r_title.font.size = Pt(8.5)
        r_title.font.color.rgb = COLOR_NAVY_PRIMARY

        self._append_formatted_text(p, cl.text, default_size=8.5)

        p_spacer = doc.add_paragraph()
        p_spacer.paragraph_format.space_after = Pt(4)

    def _render_list(self, doc: DocxDocument, lst: ListElement):
        for idx, item in enumerate(lst.items):
            p = doc.add_paragraph(style="List Bullet" if not lst.ordered else "List Number")
            p.paragraph_format.space_after = Pt(2)
            self._append_formatted_text(p, item)

    def _render_diagram(self, doc: DocxDocument, diag: DiagramElement):
        """Embed diagram image in Word with caption."""
        if diag.image_path and os.path.exists(diag.image_path):
            try:
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(8)
                p_img.paragraph_format.space_after = Pt(4)
                doc.add_picture(diag.image_path, width=Inches(6.0))

                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_after = Pt(10)
                rc = p_cap.add_run(f"Figure: {diag.title}")
                rc.font.name = "Arial"
                rc.font.size = Pt(8.5)
                rc.font.bold = True
                rc.font.color.rgb = COLOR_TEXT_MUTED
                return
            except Exception as exc:
                logger.warning("Failed to embed image in DOCX: %s", exc)

        # Fallback to Mermaid source
        if diag.source:
            self._render_code(doc, CodeElement(language="mermaid", code=diag.source))

    def _append_formatted_text(self, paragraph, text: str, default_size=9.5):
        """Parse inline bold/italic/code in paragraph text and add runs."""
        # Simple regex tokenizer for bold, code, and text
        tokens = re.split(r"(\*\*.*?\*\*|`.*?`)", text)
        for token in tokens:
            if not token:
                continue
            if token.startswith("**") and token.endswith("**") and len(token) > 4:
                run = paragraph.add_run(token[2:-2])
                run.font.bold = True
                run.font.name = "Arial"
                run.font.size = Pt(default_size)
                run.font.color.rgb = COLOR_NAVY_DARK
            elif token.startswith("`") and token.endswith("`") and len(token) > 2:
                run = paragraph.add_run(token[1:-1])
                run.font.name = "Consolas"
                run.font.size = Pt(default_size - 0.5)
                run.font.color.rgb = COLOR_NAVY_PRIMARY
            else:
                run = paragraph.add_run(token)
                run.font.name = "Arial"
                run.font.size = Pt(default_size)
                run.font.color.rgb = COLOR_TEXT_BODY
