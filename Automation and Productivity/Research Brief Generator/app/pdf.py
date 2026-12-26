"""Lay the brief out as an A4 PDF: cover with contents, sections, linked citations and sources."""
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, FrameBreak, KeepTogether, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

from app.checks import CITATION
from app.outline import DRAFT_NOTE, check_summary, long_date, sections, source_details, source_groups

INK, MUTED, ACCENT, LINE, WARN = (HexColor(value) for value in ("#1d2733", "#5d6b7a", "#0b6e6e", "#d5dce3", "#9a4a06"))
MARGIN = 24 * mm
COVER_HEIGHT = 112 * mm

FONTS = {"Serif": "BriefSerif-Regular", "Serif-Bold": "BriefSerif-Bold", "Serif-Italic": "BriefSerif-Italic",
         "Sans": "BriefSans-Regular", "Sans-Bold": "BriefSans-Bold"}


def register_fonts() -> None:
    """Fonts travel inside the PDF, so names like Wanjikũ or Ngũgĩ print properly on any computer."""
    if "Serif" in pdfmetrics.getRegisteredFontNames():
        return
    for name, file in FONTS.items():
        pdfmetrics.registerFont(TTFont(name, Path(__file__).parent / "fonts" / f"{file}.ttf"))


def style(name: str, font: str, size: float, leading: float, **settings) -> ParagraphStyle:
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading, **{"textColor": INK, **settings})


STYLES = {item.name: item for item in (
    style("Eyebrow", "Sans-Bold", 10, 14, textColor=HexColor("#a9dcd8")),
    style("CoverTitle", "Serif-Bold", 27, 33, textColor=white, spaceBefore=8),
    style("CoverMeta", "Sans", 10.5, 15, textColor=HexColor("#d8e4ea"), spaceBefore=10),
    style("ContentsTitle", "Sans-Bold", 12, 16, textColor=ACCENT, spaceAfter=6),
    style("Contents1", "Sans", 11, 19),
    style("Contents2", "Sans", 9.5, 14.5, leftIndent=12, textColor=MUTED),
    style("Heading1", "Sans-Bold", 16, 20, textColor=ACCENT, spaceBefore=16, spaceAfter=6, keepWithNext=1),
    style("Heading2", "Serif-Bold", 12, 16, spaceBefore=8, spaceAfter=2, keepWithNext=1),
    style("Body", "Serif", 10.8, 16, spaceAfter=7),
    style("LastBody", "Serif", 10.8, 16, spaceAfter=7, keepWithNext=1),  # stays with the line under it
    style("Point", "Serif", 10.8, 16, leftIndent=13, bulletIndent=2, spaceAfter=5),
    style("Support", "Sans", 9, 12, textColor=MUTED, spaceAfter=8),
    style("Flag", "Sans-Bold", 9.5, 13, textColor=WARN, spaceBefore=4, keepWithNext=1),
    style("Source", "Serif", 10, 14, leftIndent=20, bulletIndent=0),
    style("SourceDetails", "Sans", 8.8, 12, leftIndent=20, textColor=MUTED, spaceAfter=8),
    style("Note", "Sans", 9.5, 14, textColor=MUTED),
)}


class BriefDocument(BaseDocTemplate):
    """Adds each heading to the contents page and to the PDF's own outline as it is laid out."""

    def __init__(self, target, title: str, list_findings: bool):
        super().__init__(target, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=25 * mm, bottomMargin=22 * mm,
                         title=title, author="Research Brief Generator")
        width, height = A4
        page = Frame(MARGIN, self.bottomMargin, self.width, self.height, id="page", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        band = Frame(MARGIN, height - COVER_HEIGHT, self.width, COVER_HEIGHT - 26 * mm, id="band", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        below = Frame(MARGIN, 15 * mm, self.width, height - COVER_HEIGHT - 25 * mm, id="below", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([
            PageTemplate(id="Cover", frames=[band, below], onPage=self.draw_cover),
            PageTemplate(id="Page", frames=[page], onPage=self.draw_page),
        ])
        self.list_findings = list_findings
        self.short_title = title if len(title) <= 80 else title[:77].rstrip() + "..."

    @staticmethod
    def draw_cover(canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(HexColor("#12333f"))
        canvas.rect(0, height - COVER_HEIGHT, width, COVER_HEIGHT, stroke=0, fill=1)
        canvas.restoreState()

    def draw_page(self, canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFont("Sans", 8.8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, height - 15 * mm, self.short_title)
        canvas.drawRightString(width - MARGIN, 12 * mm, str(doc.page))
        canvas.setStrokeColor(LINE)
        canvas.line(MARGIN, height - 18 * mm, width - MARGIN, height - 18 * mm)
        canvas.restoreState()

    def beforeDocument(self):
        self.first_section_page = None  # the document is laid out several times, until the contents page is right

    def afterFlowable(self, flowable):
        level = {"Heading1": 0, "Heading2": 1}.get(getattr(getattr(flowable, "style", None), "name", ""))
        if level is None:
            return
        text, key = flowable.getPlainText(), f"heading-{self.seq.nextf('heading')}"
        if self.first_section_page is None:
            self.first_section_page = self.page
        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(text, key, level=level, closed=level == 0)
        if level == 0 or self.list_findings:
            self.notify("TOCEntry", (level, escape(text), self.page, key))


def with_links(text: str, known: set[int]) -> str:
    """Escape the text and make each citation jump to its entry in the sources."""
    def link(match):
        numbers = [int(value) for value in match.group(1).split(",")]
        linked = [f'<a href="#source-{number}" color="#0b6e6e">{number}</a>' if number in known else str(number) for number in numbers]
        return f'<font name="Sans" size="9" color="#0b6e6e">[{",&nbsp;".join(linked)}]</font>'

    return CITATION.sub(link, escape(text))


def block_flowables(block: tuple, known: set[int]) -> list:
    kind, *parts = block
    if kind == "text":
        return [Paragraph(with_links(parts[0], known), STYLES["Body"])]
    if kind == "point":
        return [Paragraph(with_links(parts[0], known), STYLES["Point"], bulletText="•")]
    if kind == "action":
        action, reason = (with_links(part, known) for part in parts)
        return [Paragraph(f'<font name="Serif-Bold">{action}</font> {reason}', STYLES["Point"], bulletText="•")]
    if kind == "flag":
        section, sentence, problem = parts
        return [Paragraph(f"{escape(problem)} ({escape(section)})", STYLES["Flag"]), Paragraph(with_links(sentence, known), STYLES["Body"])]
    heading, text, support = parts
    pieces = [Paragraph(escape(heading), STYLES["Heading2"])]
    *earlier, last = text.split("\n\n")
    pieces += [Paragraph(with_links(part, known), STYLES["Body"]) for part in earlier]
    pieces.append(Paragraph(with_links(last, known), STYLES["LastBody"]))
    return pieces + [Paragraph(support, STYLES["Support"])]


def source_flowables(source: dict, retrieved: str) -> list:
    title = f'<a name="source-{source["id"]}"/><a href={quoteattr(source["url"])} color="#0b6e6e">{escape(source["title"])}</a>'
    return [
        Paragraph(title, STYLES["Source"], bulletText=f"{source['id']}."),
        Paragraph(escape(source_details(source, retrieved)), STYLES["SourceDetails"]),
    ]


def build_pdf(brief: dict) -> bytes:
    register_fonts()
    pdf, fits = lay_out(brief, list_findings=True)
    # With many findings the contents run past the cover and leave a nearly empty page, so list the sections only
    return pdf if fits else lay_out(brief, list_findings=False)[0]


def lay_out(brief: dict, list_findings: bool) -> tuple[bytes, bool]:
    """The PDF, and whether its contents fit on the cover."""
    cited = sum(source["cited"] for source in brief["sources"])
    known = {source["id"] for source in brief["sources"]}

    contents = TableOfContents(levelStyles=[STYLES["Contents1"], STYLES["Contents2"]], dotsMinLevel=-1)
    checked = Table([[Paragraph(f"{escape(check_summary(brief['checks']))} {DRAFT_NOTE}", STYLES["Note"])]], colWidths="100%")
    checked.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.7, LINE), ("TOPPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))

    story = [
        NextPageTemplate("Page"),
        Paragraph("Research brief", STYLES["Eyebrow"]),
        Paragraph(escape(brief["title"]), STYLES["CoverTitle"]),
        Paragraph(f"{long_date(brief['date'])} · {cited} sources cited", STYLES["CoverMeta"]),
        FrameBreak(),
        Paragraph("Contents", STYLES["ContentsTitle"]), contents, Spacer(1, 10), checked, PageBreak(),
    ]
    for heading, blocks in sections(brief):
        story.append(Paragraph(heading, STYLES["Heading1"]))
        for block in blocks:
            story += block_flowables(block, known)
    for heading, (first, *others) in source_groups(brief):
        # The heading goes in the same block as the first source, so it can't be left alone at the foot of a page
        story.append(KeepTogether([Paragraph(heading, STYLES["Heading1"]), *source_flowables(first, brief["date"])]))
        story += [KeepTogether(source_flowables(source, brief["date"])) for source in others]

    target = BytesIO()
    document = BriefDocument(target, brief["title"], list_findings)
    document.multiBuild(story)
    return target.getvalue(), document.first_section_page == 2

