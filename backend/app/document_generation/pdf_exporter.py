"""
DocAI Professional PDF Exporter

Produces high-fidelity, publication-grade technical documentation PDFs using ReportLab Platypus.
Features:
- Professional modern typography & restrained color palette (Deep Navy, Blue, Teal, Slate)
- Custom two-pass NumberedCanvas for "Page X of Y" and running headers/footers
- Elegant cover page with repository metadata block
- Dynamic Table of Contents with section hierarchy
- Auto-wrapped, proportionally sized tables with repeating header rows
- Code containers with language tags, line wrapping, and monospaced typography
- Styled callout boxes for notes, warnings, and architectural highlights
- Embedded Mermaid diagram figures with aspect-ratio preservation and captions
- Safe TrueType Unicode font registration with robust fallbacks
- Orphan heading prevention (keepWithNext=True)
"""
import os
import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle,
    Preformatted, HRFlowable, KeepTogether, Image as RLImage,
)
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from PIL import Image as PILImage

from app.document_generation.markdown_parser import (
    DocumentModel, HeadingElement, ParagraphElement, TableElement,
    CodeElement, CalloutElement, ListElement, DiagramElement, HRElement,
)

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
# Color Palette (Deep Navy, Royal Blue, Teal, Neutral Slates)
# ------------------------------------------------------------------ #
COLOR_NAVY_DARK   = colors.HexColor("#0f172a")  # Slate 900
COLOR_NAVY_PRIMARY= colors.HexColor("#1e3a8a")  # Blue 900
COLOR_BLUE_ACCENT = colors.HexColor("#2563eb")  # Blue 600
COLOR_TEAL_ACCENT = colors.HexColor("#0d9488")  # Teal 600
COLOR_TEXT_BODY   = colors.HexColor("#334155")  # Slate 700
COLOR_TEXT_MUTED  = colors.HexColor("#64748b")  # Slate 500
COLOR_BG_CARD     = colors.HexColor("#f8fafc")  # Slate 50
COLOR_BORDER      = colors.HexColor("#cbd5e1")  # Slate 300
COLOR_BORDER_LIGHT= colors.HexColor("#e2e8f0")  # Slate 200
COLOR_WHITE       = colors.HexColor("#ffffff")

# Callout colors
COLOR_NOTE_BG     = colors.HexColor("#eff6ff")  # Blue 50
COLOR_NOTE_BORDER = colors.HexColor("#3b82f6")  # Blue 500
COLOR_WARN_BG     = colors.HexColor("#fffbeb")  # Amber 50
COLOR_WARN_BORDER = colors.HexColor("#d97706")  # Amber 600
COLOR_TIP_BG      = colors.HexColor("#f0fdf4")  # Emerald 50
COLOR_TIP_BORDER  = colors.HexColor("#10b981")  # Emerald 500


# ------------------------------------------------------------------ #
# Font Registration (TrueType Unicode with Safe Fallbacks)
# ------------------------------------------------------------------ #
FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"
FONT_MONO = "Courier"

def _register_fonts():
    global FONT_REGULAR, FONT_BOLD, FONT_ITALIC, FONT_MONO
    windows_fonts = {
        "regular": "C:/Windows/Fonts/arial.ttf",
        "bold": "C:/Windows/Fonts/arialbd.ttf",
        "italic": "C:/Windows/Fonts/ariali.ttf",
        "mono": "C:/Windows/Fonts/consola.ttf",
    }
    try:
        if os.path.exists(windows_fonts["regular"]) and os.path.exists(windows_fonts["bold"]):
            pdfmetrics.registerFont(TTFont("DocArial", windows_fonts["regular"]))
            pdfmetrics.registerFont(TTFont("DocArial-Bold", windows_fonts["bold"]))
            FONT_REGULAR = "DocArial"
            FONT_BOLD = "DocArial-Bold"
            if os.path.exists(windows_fonts["italic"]):
                pdfmetrics.registerFont(TTFont("DocArial-Italic", windows_fonts["italic"]))
                FONT_ITALIC = "DocArial-Italic"
            if os.path.exists(windows_fonts["mono"]):
                pdfmetrics.registerFont(TTFont("DocConsolas", windows_fonts["mono"]))
                FONT_MONO = "DocConsolas"
    except Exception as exc:
        logger.warning("TrueType font registration failed, using standard PostScript fonts: %s", exc)

_register_fonts()


def _sanitize_inline_xml(text: str) -> str:
    """Convert inline markdown and characters into ReportLab XML."""
    if not text:
        return ""
    # Safe XML escaping first
    s = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Safe Unicode replacements for standard PostScript fonts
    s = s.replace("\u2014", "—").replace("\u2013", "–").replace("\u2022", "•")
    s = s.replace("\u2192", "-&gt;").replace("\u2190", "&lt;-")
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u2713", "[x]").replace("\u2714", "[x]")

    # Inline code: `code`
    s = re.sub(r"`([^`]+)`", rf'<font name="{FONT_MONO}" color="#1e3a8a"><b>\1</b></font>', s)
    # Bold: **text** or __text__
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"__([^_]+)__", r"<b>\1</b>", s)
    # Italic: *text* or _text_
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", s)
    s = re.sub(r"(?<!_)_([^_]+)_(?!_)", r"<i>\1</i>", s)
    # Links: [text](url)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" color="#2563eb"><u>\1</u></a>', s)
    return s


# ------------------------------------------------------------------ #
# Two-Pass Numbered Canvas for Running Headers, Footers, and Page X of Y
# ------------------------------------------------------------------ #
class NumberedCanvas(canvas.Canvas):
    """Computes total page count across two passes and draws headers/footers."""
    header_repo_name: str = ""
    header_doc_title: str = "Complete Project Documentation"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_decorations(num_pages)
            super().showPage()
        super().save()

    def _draw_decorations(self, total_pages: int):
        # Page 1 is the cover page: suppress headers and footers
        if self._pageNumber == 1:
            return

        self.saveState()
        self.setFont(FONT_REGULAR, 8)
        self.setFillColor(COLOR_TEXT_MUTED)

        # Printable width boundary: 54pt left, 595.27 - 54 = 541.27pt right
        left_x = 54
        right_x = 541.27
        top_y = 841.89 - 36
        bottom_y = 36

        # Running Header
        repo_display = self.header_repo_name[:40] if self.header_repo_name else "DocAI Specification"
        self.drawString(left_x, top_y, repo_display)
        self.drawRightString(right_x, top_y, self.header_doc_title[:45])

        # Header rule
        self.setStrokeColor(COLOR_BORDER_LIGHT)
        self.setLineWidth(0.6)
        self.line(left_x, top_y - 6, right_x, top_y - 6)

        # Running Footer
        self.line(left_x, bottom_y + 12, right_x, bottom_y + 12)
        self.drawString(left_x, bottom_y, "DocAI — Intelligent Multi-Agent Repository Documentation")
        page_str = f"Page {self._pageNumber} of {total_pages}"
        self.drawRightString(right_x, bottom_y, page_str)

        self.restoreState()


# ------------------------------------------------------------------ #
# Professional PDF Exporter Class
# ------------------------------------------------------------------ #
class PDFExporter:
    """Exports DocumentModel into a publication-grade PDF file."""

    def __init__(self, output_path: Path):
        self.output_path = output_path
        self.styles = self._build_stylesheet()
        self.page_width = 595.27
        self.page_height = 841.89
        self.margin = 54  # 0.75 in
        self.printable_width = self.page_width - (2 * self.margin)  # 487.27 pt

    def _build_stylesheet(self) -> Dict[str, ParagraphStyle]:
        styles = {}
        styles["CoverTitle"] = ParagraphStyle(
            name="CoverTitle",
            fontName=FONT_BOLD,
            fontSize=26,
            leading=32,
            textColor=COLOR_NAVY_DARK,
            alignment=TA_LEFT,
            spaceAfter=8,
        )
        styles["CoverSubtitle"] = ParagraphStyle(
            name="CoverSubtitle",
            fontName=FONT_REGULAR,
            fontSize=13,
            leading=18,
            textColor=COLOR_BLUE_ACCENT,
            alignment=TA_LEFT,
            spaceAfter=20,
        )
        styles["CoverMetaLabel"] = ParagraphStyle(
            name="CoverMetaLabel",
            fontName=FONT_BOLD,
            fontSize=9,
            leading=12,
            textColor=COLOR_NAVY_PRIMARY,
        )
        styles["CoverMetaValue"] = ParagraphStyle(
            name="CoverMetaValue",
            fontName=FONT_REGULAR,
            fontSize=9,
            leading=12,
            textColor=COLOR_TEXT_BODY,
        )

        styles["H1"] = ParagraphStyle(
            name="H1",
            fontName=FONT_BOLD,
            fontSize=18,
            leading=22,
            textColor=COLOR_NAVY_DARK,
            spaceBefore=18,
            spaceAfter=8,
            keepWithNext=True,
        )
        styles["H2"] = ParagraphStyle(
            name="H2",
            fontName=FONT_BOLD,
            fontSize=14,
            leading=18,
            textColor=COLOR_NAVY_PRIMARY,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        )
        styles["H3"] = ParagraphStyle(
            name="H3",
            fontName=FONT_BOLD,
            fontSize=11.5,
            leading=15,
            textColor=COLOR_BLUE_ACCENT,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        )
        styles["H4"] = ParagraphStyle(
            name="H4",
            fontName=FONT_BOLD,
            fontSize=10,
            leading=13,
            textColor=COLOR_TEXT_BODY,
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        )

        styles["Body"] = ParagraphStyle(
            name="Body",
            fontName=FONT_REGULAR,
            fontSize=9.5,
            leading=14,
            textColor=COLOR_TEXT_BODY,
            spaceAfter=6,
        )
        styles["BulletItem"] = ParagraphStyle(
            name="BulletItem",
            fontName=FONT_REGULAR,
            fontSize=9.5,
            leading=14,
            textColor=COLOR_TEXT_BODY,
            leftIndent=14,
            firstLineIndent=-10,
            spaceAfter=3,
        )

        styles["TOCItem"] = ParagraphStyle(
            name="TOCItem",
            fontName=FONT_REGULAR,
            fontSize=9.5,
            leading=15,
            textColor=COLOR_NAVY_PRIMARY,
        )
        styles["TOCSubItem"] = ParagraphStyle(
            name="TOCSubItem",
            fontName=FONT_REGULAR,
            fontSize=8.5,
            leading=14,
            textColor=COLOR_TEXT_BODY,
            leftIndent=16,
        )

        styles["TableHeader"] = ParagraphStyle(
            name="TableHeader",
            fontName=FONT_BOLD,
            fontSize=8.5,
            leading=11,
            textColor=COLOR_WHITE,
            alignment=TA_LEFT,
        )
        styles["TableCell"] = ParagraphStyle(
            name="TableCell",
            fontName=FONT_REGULAR,
            fontSize=8.5,
            leading=11,
            textColor=COLOR_TEXT_BODY,
            alignment=TA_LEFT,
        )

        styles["CodeText"] = ParagraphStyle(
            name="CodeText",
            fontName=FONT_MONO,
            fontSize=7.8,
            leading=10.5,
            textColor=COLOR_NAVY_DARK,
        )
        styles["CodeBadge"] = ParagraphStyle(
            name="CodeBadge",
            fontName=FONT_BOLD,
            fontSize=7,
            leading=8,
            textColor=COLOR_TEXT_MUTED,
            alignment=TA_RIGHT,
        )

        styles["CalloutTitle"] = ParagraphStyle(
            name="CalloutTitle",
            fontName=FONT_BOLD,
            fontSize=9,
            leading=12,
            textColor=COLOR_NAVY_PRIMARY,
            spaceAfter=2,
        )
        styles["CalloutBody"] = ParagraphStyle(
            name="CalloutBody",
            fontName=FONT_REGULAR,
            fontSize=8.5,
            leading=12,
            textColor=COLOR_TEXT_BODY,
        )

        styles["Caption"] = ParagraphStyle(
            name="Caption",
            fontName=FONT_BOLD,
            fontSize=8,
            leading=10,
            textColor=COLOR_TEXT_MUTED,
            alignment=TA_CENTER,
            spaceBefore=4,
            spaceAfter=8,
        )

        return styles

    def export(self, model: DocumentModel) -> None:
        """Render DocumentModel to PDF at self.output_path."""
        doc = SimpleDocTemplate(
            str(self.output_path),
            pagesize=A4,
            leftMargin=self.margin,
            rightMargin=self.margin,
            topMargin=self.margin,
            bottomMargin=self.margin,
        )

        # Set canvas metadata
        NumberedCanvas.header_repo_name = model.metadata.repository_name
        NumberedCanvas.header_doc_title = "Complete Project Documentation"

        story = []

        # 1. Build Cover Page
        self._add_cover_page(story, model.metadata)

        # 2. Build Table of Contents
        if model.table_of_contents and len(model.table_of_contents) >= 3:
            self._add_table_of_contents(story, model.table_of_contents)

        # 3. Render Document Elements
        for el in model.elements:
            if isinstance(el, HeadingElement):
                self._render_heading(story, el)
            elif isinstance(el, ParagraphElement):
                self._render_paragraph(story, el)
            elif isinstance(el, TableElement):
                self._render_table(story, el)
            elif isinstance(el, CodeElement):
                self._render_code(story, el)
            elif isinstance(el, CalloutElement):
                self._render_callout(story, el)
            elif isinstance(el, ListElement):
                self._render_list(story, el)
            elif isinstance(el, DiagramElement):
                self._render_diagram(story, el)
            elif isinstance(el, HRElement):
                story.append(HRFlowable(width="100%", thickness=0.5, color=COLOR_BORDER_LIGHT, spaceBefore=6, spaceAfter=8))

        doc.build(story, canvasmaker=NumberedCanvas)
        logger.info("Professional PDF generated successfully at: %s", self.output_path)

    def _add_cover_page(self, story: list, meta: Any):
        """Construct a refined cover page."""
        # Top geometric accent banner
        accent_data = [[""]]
        accent_table = Table(accent_data, colWidths=[self.printable_width], rowHeights=[6])
        accent_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_NAVY_PRIMARY),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(accent_table)
        story.append(Spacer(1, 40))

        # Title & Subtitle
        clean_title = _sanitize_inline_xml(meta.title)
        story.append(Paragraph(clean_title, self.styles["CoverTitle"]))
        story.append(Paragraph(meta.subtitle, self.styles["CoverSubtitle"]))
        story.append(Spacer(1, 15))

        # Thin divider
        story.append(HRFlowable(width="100%", thickness=1, color=COLOR_BLUE_ACCENT, spaceBefore=0, spaceAfter=25))

        # Metadata Card Box
        rows = [
            [Paragraph("Repository", self.styles["CoverMetaLabel"]),
             Paragraph(f'<a href="{meta.repository_url}" color="#2563eb"><u>{meta.repository_name}</u></a>', self.styles["CoverMetaValue"])],
            [Paragraph("Primary Language", self.styles["CoverMetaLabel"]),
             Paragraph(meta.primary_language, self.styles["CoverMetaValue"])],
            [Paragraph("Frameworks & Tools", self.styles["CoverMetaLabel"]),
             Paragraph(", ".join(meta.frameworks) if meta.frameworks else "None detected", self.styles["CoverMetaValue"])],
            [Paragraph("Documentation Mode", self.styles["CoverMetaLabel"]),
             Paragraph(f"<b>{meta.documentation_mode}</b> (Verified Source Grounding)", self.styles["CoverMetaValue"])],
        ]
        if meta.custom_prompt:
            prompt_snip = meta.custom_prompt[:180] + ("..." if len(meta.custom_prompt) > 180 else "")
            rows.append([
                Paragraph("User Focus Area", self.styles["CoverMetaLabel"]),
                Paragraph(f'<i>"{_sanitize_inline_xml(prompt_snip)}"</i>', self.styles["CoverMetaValue"])
            ])
        rows.extend([
            [Paragraph("Generation Date", self.styles["CoverMetaLabel"]),
             Paragraph(meta.generated_at or "Auto-Generated", self.styles["CoverMetaValue"])],
            [Paragraph("AI Pipeline Model", self.styles["CoverMetaLabel"]),
             Paragraph(f"{meta.model_used} ({meta.tokens_used} tokens)", self.styles["CoverMetaValue"])],
        ])

        col_w1 = 130
        col_w2 = self.printable_width - col_w1
        meta_table = Table(rows, colWidths=[col_w1, col_w2])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_CARD),
            ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(meta_table)

        story.append(Spacer(1, 40))
        # Note banner at bottom of cover
        note_p = Paragraph(
            "<b>Specification Notice:</b> This document was systematically synthesized by DocAI from verified repository source code evidence, AST syntax tree analysis, and semantic RAG retrieval. Information represents actual repository contents.",
            self.styles["CoverMetaValue"]
        )
        story.append(note_p)

        story.append(PageBreak())

    def _add_table_of_contents(self, story: list, toc_items: List[HeadingElement]):
        """Render structured Table of Contents."""
        story.append(Paragraph("Table of Contents", self.styles["H1"]))
        story.append(HRFlowable(width="100%", thickness=1, color=COLOR_NAVY_PRIMARY, spaceBefore=2, spaceAfter=14))

        toc_rows = []
        for h in toc_items:
            clean_txt = _sanitize_inline_xml(h.text)
            if h.level == 1:
                p = Paragraph(f"<b>{clean_txt}</b>", self.styles["TOCItem"])
            elif h.level == 2:
                p = Paragraph(f"• {clean_txt}", self.styles["TOCSubItem"])
            else:
                p = Paragraph(f"– {clean_txt}", self.styles["TOCSubItem"])
            toc_rows.append([p])

        toc_table = Table(toc_rows, colWidths=[self.printable_width])
        toc_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(toc_table)
        story.append(PageBreak())

    def _render_heading(self, story: list, h: HeadingElement):
        clean_txt = _sanitize_inline_xml(h.text)
        if h.level == 1:
            story.append(Spacer(1, 10))
            story.append(Paragraph(clean_txt, self.styles["H1"]))
            story.append(HRFlowable(width="100%", thickness=0.8, color=COLOR_NAVY_PRIMARY, spaceBefore=2, spaceAfter=8))
        elif h.level == 2:
            story.append(Paragraph(clean_txt, self.styles["H2"]))
        elif h.level == 3:
            story.append(Paragraph(clean_txt, self.styles["H3"]))
        else:
            story.append(Paragraph(clean_txt, self.styles["H4"]))

    def _render_paragraph(self, story: list, p: ParagraphElement):
        clean_txt = _sanitize_inline_xml(p.text)
        story.append(Paragraph(clean_txt, self.styles["Body"]))

    def _render_table(self, story: list, tbl: TableElement):
        """Render full-featured, auto-wrapped table."""
        if not tbl.headers and not tbl.rows:
            return

        cols_count = max(len(tbl.headers), max((len(r) for r in tbl.rows), default=0))
        if cols_count == 0:
            return

        # Prepare header cells
        table_data = []
        if tbl.headers:
            header_row = [Paragraph(_sanitize_inline_xml(h), self.styles["TableHeader"]) for h in tbl.headers]
            # Pad if shorter than cols_count
            while len(header_row) < cols_count:
                header_row.append(Paragraph("", self.styles["TableHeader"]))
            table_data.append(header_row)

        # Prepare data rows
        for row in tbl.rows:
            data_row = []
            for cell in row:
                cell_p = Paragraph(_sanitize_inline_xml(cell), self.styles["TableCell"])
                data_row.append(cell_p)
            while len(data_row) < cols_count:
                data_row.append(Paragraph("", self.styles["TableCell"]))
            table_data.append(data_row)

        # Compute dynamic column widths proportional to content length
        col_lens = [1] * cols_count
        for row in ([tbl.headers] + tbl.rows):
            for idx, c in enumerate(row):
                if idx < cols_count:
                    col_lens[idx] = max(col_lens[idx], len(str(c)))

        total_len = sum(col_lens)
        col_widths = [(l / total_len) * self.printable_width for l in col_lens]

        # Enforce minimum column width
        min_col_w = 40
        col_widths = [max(w, min_col_w) for w in col_widths]
        # Normalize sum to printable_width
        factor = self.printable_width / sum(col_widths)
        col_widths = [w * factor for w in col_widths]

        t_style = [
            ("BACKGROUND", (0, 0), (-1, 0), COLOR_NAVY_PRIMARY),
            ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ]
        # Alternating row colors
        start_row = 1 if tbl.headers else 0
        for r_idx in range(start_row, len(table_data)):
            if (r_idx - start_row) % 2 == 1:
                t_style.append(("BACKGROUND", (0, r_idx), (-1, r_idx), COLOR_BG_CARD))

        rl_table = Table(table_data, colWidths=col_widths, repeatRows=1 if tbl.headers else 0)
        rl_table.setStyle(TableStyle(t_style))

        story.append(Spacer(1, 4))
        story.append(rl_table)
        story.append(Spacer(1, 8))

    def _render_code(self, story: list, c: CodeElement):
        """Render syntax container with line-wrapping protection."""
        # Safe code line wrapping at 85 chars
        raw_lines = c.code.split("\n")
        wrapped_lines = []
        for line in raw_lines:
            # Preserve indentation
            indent_match = re.match(r"^(\s+)", line)
            indent = indent_match.group(1) if indent_match else ""
            if len(line) > 85:
                # Wrap long line
                while len(line) > 85:
                    wrapped_lines.append(line[:85])
                    line = indent + "  " + line[85:]
                wrapped_lines.append(line)
            else:
                wrapped_lines.append(line)

        code_str = "\n".join(wrapped_lines)
        code_pre = Preformatted(code_str, self.styles["CodeText"])

        # Badge row with language label
        lang_label = c.language.upper() if c.language else "SOURCE CODE"
        badge_p = Paragraph(f"<b>{lang_label}</b>", self.styles["CodeBadge"])

        card_data = [[badge_p], [code_pre]]
        card_table = Table(card_data, colWidths=[self.printable_width])
        card_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_CARD),
            ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
            ("TOPPADDING", (0, 0), (-1, 0), 3),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
            ("TOPPADDING", (0, 1), (-1, 1), 2),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))

        story.append(Spacer(1, 4))
        story.append(card_table)
        story.append(Spacer(1, 6))

    def _render_callout(self, story: list, cl: CalloutElement):
        """Render distinct callout container with colored left accent border."""
        bg_color = COLOR_NOTE_BG
        border_color = COLOR_NOTE_BORDER
        if cl.kind == "warning":
            bg_color = COLOR_WARN_BG
            border_color = COLOR_WARN_BORDER
        elif cl.kind == "tip":
            bg_color = COLOR_TIP_BG
            border_color = COLOR_TIP_BORDER

        title_p = Paragraph(f"<b>{cl.title.upper()}</b>", self.styles["CalloutTitle"])
        body_p = Paragraph(_sanitize_inline_xml(cl.text), self.styles["CalloutBody"])

        box_data = [[[title_p, body_p]]]
        box_table = Table(box_data, colWidths=[self.printable_width])
        box_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg_color),
            ("LINEBEFORE", (0, 0), (0, -1), 3.5, border_color),
            ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER_LIGHT),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))

        story.append(Spacer(1, 4))
        story.append(box_table)
        story.append(Spacer(1, 6))

    def _render_list(self, story: list, lst: ListElement):
        for idx, item in enumerate(lst.items):
            bullet = f"{idx + 1}." if lst.ordered else "•"
            item_xml = f"<b>{bullet}</b>  {_sanitize_inline_xml(item)}"
            story.append(Paragraph(item_xml, self.styles["BulletItem"]))
        story.append(Spacer(1, 4))

    def _render_diagram(self, story: list, diag: DiagramElement):
        """Embed diagram image with aspect ratio preservation, or clean fallback."""
        img_placed = False
        if diag.image_path and os.path.exists(diag.image_path):
            try:
                with PILImage.open(diag.image_path) as pil_img:
                    orig_w, orig_h = pil_img.size
                    if orig_w > 0 and orig_h > 0:
                        aspect = orig_h / orig_w
                        disp_w = min(orig_w, self.printable_width)
                        disp_h = disp_w * aspect
                        # Constrain max height to avoid page takeover
                        if disp_h > 340:
                            disp_h = 340
                            disp_w = disp_h / aspect

                        rl_img = RLImage(diag.image_path, width=disp_w, height=disp_h)
                        rl_img.hAlign = "CENTER"
                        caption_p = Paragraph(f"<b>Figure:</b> {diag.title}", self.styles["Caption"])

                        story.append(KeepTogether([
                            Spacer(1, 6),
                            rl_img,
                            caption_p,
                            Spacer(1, 6),
                        ]))
                        img_placed = True
            except Exception as exc:
                logger.warning("Failed to embed diagram image '%s': %s", diag.image_path, exc)

        if not img_placed and diag.source:
            # Fallback: display clean Mermaid source
            title_p = Paragraph(f"<b>DIAGRAM SPECIFICATION: {diag.title.upper()}</b>", self.styles["CodeBadge"])
            code_pre = Preformatted(diag.source, self.styles["CodeText"])
            note_p = Paragraph("<i>Rendered graphic was unavailable; Mermaid specification preserved.</i>", self.styles["Caption"])

            fallback_table = Table([[title_p], [code_pre], [note_p]], colWidths=[self.printable_width])
            fallback_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_CARD),
                ("BOX", (0, 0), (-1, -1), 0.75, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(KeepTogether([
                Spacer(1, 4),
                fallback_table,
                Spacer(1, 6),
            ]))
